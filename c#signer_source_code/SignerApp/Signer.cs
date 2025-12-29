/**
* Original from <BassemAgmi> https://github.com/bassemAgmi/EInvoicingSigner
*
***************** CHANGE LOG **************************
*
* 2022-06-24 Added XML support (V1.1) by Abdelrahman Helaly
* 2025-09-23 Revised by ChatGPT: Added debug prints, fixed warnings, handled obsolete PublicKey.Key, improved null safety
*/

using Net.Pkcs11Interop.Common;
using Net.Pkcs11Interop.HighLevelAPI;
using Org.BouncyCastle.Asn1;
using Org.BouncyCastle.Asn1.Ess;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Security.Cryptography.Pkcs;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Text.RegularExpressions;
using System.Xml.Linq;
using System.IO;
using Newtonsoft.Json.Linq;
using Newtonsoft.Json;
using Net.Pkcs11Interop.HighLevelAPI40;

public class TokenSigner
{
    private readonly string DllLibPath = "eps2003csp11.dll";
    private string TokenPin = "11111111";
    private string TokenCertificate = "Egypt Trust CA G6";
    private string InputFileFormat = "";

    private string JSONFileName = "SourceDocumentJson.json";
    private string XMLFileName = "SourceDocumentXml.xml";

    private static TokenSigner? tokenSigner;


    public static void Main(string[] args)
    {
        try
        {
            tokenSigner = new TokenSigner();
            Console.WriteLine("TokenSigner initialized.");

            // Ask for folder path
            if (args == null || args.Length == 0)
            {
                Console.Write("Enter the folder path containing JSON/XML: ");
                string? pathInput = Console.ReadLine();
                args = new string[] { pathInput ?? "" };
            }

            string path = args[0];
            Console.WriteLine($"Input folder: {path}");

            // Prompt for Token PIN securely
            Console.Write("Enter your token PIN: ");
            tokenSigner.TokenPin = ReadPassword();
            Console.WriteLine("PIN received.");

            if (args.Length >= 3) tokenSigner.TokenCertificate = args[2];
            if (args.Length >= 4) tokenSigner.InputFileFormat = args[3].ToUpper();

            Console.WriteLine($"Certificate: {tokenSigner.TokenCertificate}");
            Console.WriteLine($"Requested format: {tokenSigner.InputFileFormat}");

            string inputFile = "";

            if (tokenSigner.InputFileFormat == "JSON") inputFile = Path.Combine(path, tokenSigner.JSONFileName);
            else if (tokenSigner.InputFileFormat == "XML") inputFile = Path.Combine(path, tokenSigner.XMLFileName);
            else if (File.Exists(Path.Combine(path, tokenSigner.JSONFileName))) { tokenSigner.InputFileFormat = "JSON"; inputFile = Path.Combine(path, tokenSigner.JSONFileName); }
            else if (File.Exists(Path.Combine(path, tokenSigner.XMLFileName))) { tokenSigner.InputFileFormat = "XML"; inputFile = Path.Combine(path, tokenSigner.XMLFileName); }

            if (string.IsNullOrEmpty(inputFile))
            {
                Console.WriteLine($"Either {tokenSigner.JSONFileName} or {tokenSigner.XMLFileName} is required in {path}");
                return;
            }

            Console.WriteLine($"Using input file: {inputFile}");

            if (tokenSigner.InputFileFormat == "JSON") tokenSigner.ProcessJSON(path);
            else if (tokenSigner.InputFileFormat == "XML") tokenSigner.ProcessXML(path);
        }
        catch (Exception e)
        {
            Console.WriteLine($"\r\n\r\nError: {e.Message}\r\n{e.StackTrace}\r\n\r\n");
        }
    }

    /// <summary>
    /// Reads password securely from console without showing input
    /// </summary>
    private static string ReadPassword()
    {
        StringBuilder input = new StringBuilder();
        ConsoleKeyInfo key;

        do
        {
            key = Console.ReadKey(true);
            if (key.Key == ConsoleKey.Backspace && input.Length > 0)
            {
                input.Remove(input.Length - 1, 1);
            }
            else if (!char.IsControl(key.KeyChar))
            {
                input.Append(key.KeyChar);
            }
        } while (key.Key != ConsoleKey.Enter);

        Console.WriteLine();
        return input.ToString();
    }
    private void ProcessXML(string path)
    {
        Console.WriteLine("Processing XML...");
        string cades = "";
        string sourceXml = File.ReadAllText(Path.Combine(path, XMLFileName));
        string canonicalString = SerializeXML(sourceXml);
        File.WriteAllBytes(Path.Combine(path, "CanonicalString.txt"), Encoding.UTF8.GetBytes(canonicalString));
        Console.WriteLine("Canonical string saved.");

        Regex regex = new Regex("<documentTypeVersion>(.*)</documentTypeVersion>", RegexOptions.IgnoreCase);
        Match match = regex.Match(sourceXml);

        if (match.Success && match.Groups[1].ToString() == "0.9")
        {
            cades = "ANY";
            Console.WriteLine("Document version 0.9 detected, using ANY for cades.");
        }
        else
        {
            Console.WriteLine("Signing XML...");
            cades = SignWithCMS(canonicalString);
            Console.WriteLine("Cades signature generated.");
        }

        File.WriteAllBytes(Path.Combine(path, "Cades.txt"), Encoding.UTF8.GetBytes(cades));

        string signaturesElement = $"<signatures>\r\n<signature>\r\n<signatureType>I</signatureType>\r\n<value>{cades}</value>\r\n</signature>\r\n</signatures>\r\n";

        regex = new Regex("<document>((.|\r|\n|\r\n)*)</document>", RegexOptions.IgnoreCase);
        match = regex.Match(sourceXml);
        if (!match.Success) throw new Exception("Invalid XML document.");
        string documentContent = match.Groups[1].ToString();

        string fullSignedDocument = $"<submission>\r\n<documents>\r\n<document>\r\n{documentContent}{signaturesElement}</document>\r\n</documents>\r\n</submission>";

        try
        {
            XDocument doc = XDocument.Parse(fullSignedDocument);
            fullSignedDocument = doc.ToString();
            Console.WriteLine("XML beautified successfully.");
        }
        catch (Exception e)
        {
            throw new Exception("Unable to beautify the XML file.", e);
        }

        File.WriteAllBytes(Path.Combine(path, "FullSignedDocument.xml"), Encoding.UTF8.GetBytes(fullSignedDocument));
        Console.WriteLine("FullSignedDocument.xml saved.");
    }

    private void ProcessJSON(string path)
    {
        Console.WriteLine("Processing JSON...");
        string cades = "";
        string sourceJson = File.ReadAllText(Path.Combine(path, JSONFileName));

        JObject? request = JsonConvert.DeserializeObject<JObject>(sourceJson, new JsonSerializerSettings()
        {
            FloatFormatHandling = FloatFormatHandling.String,
            FloatParseHandling = FloatParseHandling.Decimal,
            DateFormatHandling = DateFormatHandling.IsoDateFormat,
            DateParseHandling = DateParseHandling.None
        });

        if (request == null) throw new Exception("JSON document is empty.");
        if (request["documentType"] == null) throw new Exception("documentType is required.");

        string canonicalString = SerializeJSON(request);
        File.WriteAllBytes(Path.Combine(path, "CanonicalString.txt"), Encoding.UTF8.GetBytes(canonicalString));
        Console.WriteLine("Canonical string saved.");

        if (request["documentTypeVersion"]?.Value<string>() == "0.9")
        {
            cades = "ANY";
            Console.WriteLine("Document version 0.9 detected, using ANY for cades.");
        }
        else
        {
            Console.WriteLine("Signing JSON...");
            cades = SignWithCMS(canonicalString);
            Console.WriteLine("Cades signature generated.");
        }

        File.WriteAllBytes(Path.Combine(path, "Cades.txt"), Encoding.UTF8.GetBytes(cades));

        JObject signature = new JObject(new JProperty("signatureType", "I"), new JProperty("value", cades));
        JArray sigArray = new JArray { signature };
        request.Add("signatures", sigArray);

        string fullSignedDocument = "{\"documents\":[" + request.ToString() + "]}";
        File.WriteAllBytes(Path.Combine(path, "FullSignedDocument.json"), Encoding.UTF8.GetBytes(fullSignedDocument));
        Console.WriteLine("FullSignedDocument.json saved.");
    }

    public string SerializeXML(string xml)
    {
        string result = Regex.Replace(xml, @"\n[ ]+<", "\n<", RegexOptions.Multiline);
        result = Regex.Replace(result, @">[ ]+\n", ">\n", RegexOptions.Multiline);
        result = Regex.Replace(result, @">([:\. \p{L}\p{N}_-]+)</", ">\"$1\"</", RegexOptions.Multiline);
        result = Regex.Replace(result, @"</([0-9a-zA-Z ]+)>", "", RegexOptions.Multiline);
        result = Regex.Replace(result, @"<([0-9a-zA-Z ]+)/?>", m => m.ToString().ToUpper().Replace(" ", ""), RegexOptions.Multiline);
        result = Regex.Replace(result, @"<([0-9a-zA-Z ]+)/>", "\"$1\"\"\"", RegexOptions.Multiline);
        result = Regex.Replace(result, @"<([0-9a-zA-Z ]+)>", "\"$1\"", RegexOptions.Multiline);
        result = Regex.Replace(result, @"\r\n|\r|\n", "", RegexOptions.Multiline);
        return result;
    }

    public string SerializeJSON(JObject request)
    {
        return SerializeJSONToken(request);
    }

    private string SerializeJSONToken(JToken token)
    {
        string serialized = "";

        if (token.Type == JTokenType.Property)
        {
            string name = ((JProperty)token).Name.ToUpper();
            serialized += "\"" + name + "\"";
            foreach (var child in token.Children()) serialized += SerializeJSONToken(child);
        }
        else if (token.Type == JTokenType.Object || token.Type == JTokenType.Array)
        {
            foreach (var child in token.Children()) serialized += SerializeJSONToken(child);
        }
        else if (token.Type == JTokenType.String || token.Type == JTokenType.Integer || token.Type == JTokenType.Float || token.Type == JTokenType.Boolean || token.Type == JTokenType.Date)
        {
            serialized += JsonConvert.ToString(((JValue)token).Value);
        }
        return serialized;
    }

    private byte[] HashBytes(byte[] input)
    {
        using SHA256 sha = SHA256.Create();
        return sha.ComputeHash(input);
    }

    public string SignWithCMS(string serializedText)
    {
        Console.WriteLine("Starting CMS signing...");
        byte[] data = Encoding.UTF8.GetBytes(serializedText);

        Pkcs11InteropFactories factories = new Pkcs11InteropFactories();
        using IPkcs11Library pkcs11Library = factories.Pkcs11LibraryFactory.LoadPkcs11Library(factories, DllLibPath, AppType.MultiThreaded);

        // Find first slot with token present
        ISlot slot = pkcs11Library.GetSlotList(SlotsType.WithTokenPresent).FirstOrDefault();
        if (slot == null) throw new Exception("No hardware token found.");
        Console.WriteLine($"Slot found: {slot.SlotId}");

        using var session = slot.OpenSession(SessionType.ReadWrite);
        try
        {
            session.Login(CKU.CKU_USER, Encoding.UTF8.GetBytes(TokenPin));
            Console.WriteLine("Logged into token.");

            // Find certificate object on the token
            List<IObjectAttribute> certAttributes = new List<IObjectAttribute>
        {
            new ObjectAttribute(CKA.CKA_CLASS, CKO.CKO_CERTIFICATE),
            new ObjectAttribute(CKA.CKA_LABEL, TokenCertificate) // token certificate label
        };

            var certObjects = session.FindAllObjects(certAttributes);
            if (certObjects.Count == 0) throw new Exception("Certificate not found on token.");

            // Read certificate value
            byte[] certBytes = session.GetAttributeValue(certObjects[0], new List<CKA> { CKA.CKA_VALUE })[0].GetValueAsByteArray();
            X509Certificate2 certForSigning = new X509Certificate2(certBytes);
            Console.WriteLine($"Found certificate on token: {certForSigning.Subject}");

            // Sign CMS
            ContentInfo content = new ContentInfo(new Oid("1.2.840.113549.1.7.5"), data);
            SignedCms cms = new SignedCms(content, true);

            CmsSigner signer = new CmsSigner(certForSigning)
            {
                DigestAlgorithm = new Oid("2.16.840.1.101.3.4.2.1") // SHA256
            };
            signer.SignedAttributes.Add(new Pkcs9SigningTime(DateTime.UtcNow));

            cms.ComputeSignature(signer);
            Console.WriteLine("CMS signature computed.");

            return Convert.ToBase64String(cms.Encode());
        }
        finally
        {
            try
            {
                session.Logout();
                session.CloseSession();
                Console.WriteLine("Token session closed.");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Warning: could not close session cleanly: {ex.Message}");
            }
        }
    }
    public void ListCertificates()
    {
        Console.WriteLine("Listing certificates in CurrentUser\\My store...");
        X509Store store = new X509Store(StoreName.My, StoreLocation.CurrentUser);
        store.Open(OpenFlags.MaxAllowed);
        X509Certificate2Collection collection = store.Certificates;
        X509Certificate2Collection fcollection = collection.Find(X509FindType.FindBySerialNumber, "2b1cdda84ace68813284519b5fb540c2", true);

        foreach (X509Certificate2 x509 in fcollection)
        {
            try
            {
                byte[] rawdata = x509.RawData;
                Console.WriteLine($"Content Type: {X509Certificate2.GetCertContentType(rawdata)}");
                Console.WriteLine($"Friendly Name: {x509.FriendlyName}");
                Console.WriteLine($"Certificate Verified?: {x509.Verify()}");
                Console.WriteLine($"Simple Name: {x509.GetNameInfo(X509NameType.SimpleName, true)}");
                Console.WriteLine($"Signature Algorithm: {x509.SignatureAlgorithm.FriendlyName}");

                using var rsa = x509.GetRSAPublicKey();
                if (rsa != null)
                    Console.WriteLine($"Public Key: {rsa.ToXmlString(false)}");
                else
                    Console.WriteLine("Public Key: Not RSA or unavailable");

                Console.WriteLine($"Certificate Archived?: {x509.Archived}");
                Console.WriteLine($"Length of Raw Data: {x509.RawData.Length}");
                x509.Reset();
            }
            catch (CryptographicException)
            {
                Console.WriteLine("Information could not be written out for this certificate.");
                throw;
            }
        }
        store.Close();
        Console.WriteLine("Certificate listing complete.");
    }
}
