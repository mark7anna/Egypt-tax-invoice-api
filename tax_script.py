import glob
import json
import os
import sys
import subprocess
import datetime
import traceback
import numpy as np
import pandas as pd
import requests
import traceback
import hashlib

def get_token(credentials_file, scope):
    print(f"[DEBUG] Reading credentials for scope={scope}...")
    with open(credentials_file) as f:
        lines = f.readlines()
        client_id = lines[0].split()[-1]
        client_secret = lines[1].split()[-1]

    print(f"[DEBUG] Using client_id: {client_id}")
    url = "https://id.preprod.eta.gov.eg/connect/token"

    payload = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": scope,
    }

    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    print("[DEBUG] Requesting token...")
    response = requests.post(url, headers=headers, data=payload)

    if response.status_code != 200:
        print("[ERROR] Token request failed:", response.text)
        sys.exit(1)

    try:
        token = response.json()["access_token"]
        print("[DEBUG] Token retrieved successfully")
        return token
    except Exception:
        print("[ERROR] Could not retrieve token. Response:")
        print(response.text)
        sys.exit(1)

def upload_doc(invoice): 
    print(f"[DEBUG] Starting upload_doc for file: {invoice}")

    # read invoice
    df_main = pd.read_excel(invoice, nrows=1)
    print("[DEBUG] df_main (first row):")
    print(df_main)

    df_main = df_main.iloc[0]
    print("[DEBUG] df_main after loc[0]:")
    print(df_main)

    # Always set invoice time
    df_main["date"] = datetime.datetime.utcnow() - datetime.timedelta(minutes=65)
    df_main["date"] = df_main["date"].strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"[DEBUG] Invoice date set to: {df_main['date']}")

    # issuer address
    df_issuer_address = pd.read_excel(invoice, header=None, index_col=0, usecols="A:B", skiprows=2, nrows=6)
    df_issuer_address = df_issuer_address.T
    df_issuer_address.reset_index(drop=True, inplace=True)
    df_issuer_address = df_issuer_address.iloc[0]
    print("[DEBUG] Issuer address:")
    print(df_issuer_address)

    # receiver address
    df_receiver_address = pd.read_excel(invoice, header=None, index_col=0, usecols="C:D", skiprows=2, nrows=6)
    df_receiver_address = df_receiver_address.T
    df_receiver_address.reset_index(drop=True, inplace=True)
    df_receiver_address = df_receiver_address.iloc[0]
    print("[DEBUG] Receiver address:")
    print(df_receiver_address)

    # items
    df_items = pd.read_excel(invoice, header=9)
    print(f"[DEBUG] Items loaded ({len(df_items)} rows)")
    print(df_items.head())

    df_totals = df_items.sum()
    print("[DEBUG] Totals from items:")
    print(df_totals)

    numerics = df_items.select_dtypes(include=np.number).columns
    df_items[numerics] = df_items[numerics].round(8).astype(str)

    totalSalesAmount = df_totals["salesTotal"].astype(float).round(8)
    totalDiscountAmount = df_totals["discount"].astype(float).round(8)
    netAmount = df_totals["netTotal"].astype(float).round(8)
    taxTotals = df_totals["Tax"].astype(float).round(8)
    totalAmount = df_totals["totalAmount"].astype(float).round(8)

    print(f"[DEBUG] totalSalesAmount={totalSalesAmount}, totalDiscountAmount={totalDiscountAmount}, netAmount={netAmount}, taxTotals={taxTotals}, totalAmount={totalAmount}")

    invoice_lines = []
    for i, item in df_items.iterrows():
        line = {
            "description": item["description"],
            "itemType": item["itemType"],
            "itemCode": item["itemCode"],
            "unitType": "EA",
            "quantity": float(item["quantity"]),
            "internalCode": item["internalCode"],
            "salesTotal": float(item["salesTotal"]),
            "total": float(item["totalAmount"]),
            "valueDifference": 0,
            "totalTaxableFees": 0,
            "netTotal": float(item["netTotal"]),
            "itemsDiscount": 0,
            "unitValue": {
                "currencySold": "EGP",
                "amountEGP": float(item["unitValue"]),
            },
            "discount": {
                "rate": float(item["Discount Rate %"]),
                "amount": float(item["discount"]),
            },
            "taxableItems": [
                {
                    "taxType": "T1",
                    "amount": float(item["Tax"]),
                    "subType": "V009",
                    "rate": 14,
                }
            ],
        }
        invoice_lines.append(line)
        print(f"[DEBUG] Added invoice line {i+1}: {line}")

    payload = {
        "documents": [
            {
                "issuer": {
                    "address": {
                        "branchID": str(df_issuer_address["كود الفرع"]),
                        "country": df_issuer_address["الدولة"],
                        "governate": df_issuer_address["المحافظة"],
                        "regionCity": df_issuer_address["المدينة"],
                        "street": df_issuer_address["الشارع"],
                        "buildingNumber": str(df_issuer_address["رقم المبنى"]),
                    },
                    "type": "B",
                    "id": str(df_main["issuerId"]),
                    "name": df_main["issuerName"],
                },
                "receiver": {
                    "address": {
                        "country": df_receiver_address["الدولة"],
                        "governate": df_receiver_address["المحافظة"],
                        "regionCity": df_receiver_address["المدينة"],
                        "street": df_receiver_address["الشارع"],
                        "buildingNumber": str(df_receiver_address["رقم المبنى"]),
                    },
                    "type": "B",
                    "id": str(df_main["receiverId"]),
                    "name": df_main["receiverName"],
                },
                "documentType": "I" if df_main["Inv type"] == 3 else "c",
                "documentTypeVersion": "1.0",
                "dateTimeIssued": df_main["date"],
                "taxpayerActivityCode": str(df_main["Activity code"]),
                "internalID": str(df_main["InternalID"]),
                "purchaseOrderReference": str(df_main["PO number"]),
                "invoiceLines": invoice_lines,
                "totalDiscountAmount": totalDiscountAmount,
                "totalSalesAmount": totalSalesAmount,
                "netAmount": netAmount,
                "taxTotals": [{"taxType": "T1", "amount": taxTotals}],
                "totalAmount": totalAmount,
                "extraDiscountAmount": 0,
                "totalItemsDiscountAmount": 0,
            }
        ]
    }
    print("[DEBUG] Payload prepared")

    unsigned_file = "./c#_signer/SourceDocumentJson.json"
    json.dump(
        payload["documents"][0],
        open(unsigned_file, "w", encoding="utf-8"),
        indent=4,
        ensure_ascii=False,
    )
    print(f"[DEBUG] Unsigned payload written to {unsigned_file}")

    subprocess.run(["c#_signer\\SubmitInvoices.bat"])
    print("[DEBUG] SubmitInvoices.bat executed")

    with open("./c#_signer/Cades.txt", "r") as f:
        signature = f.read()
    print(f"[DEBUG] Signature content: {signature[:50]}...")

    if len(signature) < 20:
        print("[DEBUG] Signature invalid. Using documentTypeVersion=0.9")
        payload["documents"][0]["documentTypeVersion"] = "0.9"
    else:
        signed_file = "./c#_signer/FullSignedDocument.json"
        payload = json.load(open(signed_file, "r", encoding="utf-8"))
        print(f"[DEBUG] Loaded signed payload from {signed_file}")

    url = "https://api.preprod.invoicing.eta.gov.eg/api/v1/documentsubmissions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
    }
    # In upload_doc, before the requests.request("POST", ...)
    print("[DEBUG] JSON body sent to API (invoice):")
    print(json.dumps(payload, indent=2, ensure_ascii=False))

    print(f"[DEBUG] Sending request to {url}")
    response = requests.request(
        "POST",
        url,
        headers=headers,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
    )
    print(f"[DEBUG] Response status: {response.status_code}")
    print(f"[DEBUG] Response text: {response.text}")

    if response.json().get("rejectedDocuments"):
        raise Exception(f"File {invoice} is rejected.")
    if response.status_code == 422 and "identical to a previous payload" in response.text:
        old_id = payload["documents"][0]["internalID"]
    try:
        new_id = str(int(old_id) + 1)
    except ValueError:
        new_id = old_id + "_1"
    payload["documents"][0]["internalID"] = new_id
    print(f"[WARN] Duplicate payload detected. Updated InternalID: {old_id} -> {new_id}")
    
    # Re-save unsigned file
    with open(unsigned_file, "w", encoding="utf-8") as f:
        json.dump(payload["documents"][0], f, indent=4, ensure_ascii=False)

    # Re-run signer
    subprocess.run(["c#_signer\\SubmitInvoices.bat"])
    with open("./c#_signer/FullSignedDocument.json", "r", encoding="utf-8") as f:
        payload = json.load(f)

    # Retry request
    response = requests.post(
        "https://api.preprod.invoicing.eta.gov.eg/api/v1/documentsubmissions",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
    )

    print(f"[DEBUG] upload_doc completed successfully for {invoice}")
def upload_receipt(receipt_file, token):
    print(f"[DEBUG] Starting upload_receipt for file: {receipt_file}")
    try:
        # Read main receipt info
        df_main = pd.read_excel(receipt_file, nrows=1).iloc[0]

        # Issuer address
        df_issuer_address_raw = pd.read_excel(
            receipt_file, header=None, index_col=0, usecols="A:B", skiprows=2, nrows=6
        )
        df_issuer_address = df_issuer_address_raw.T.iloc[0]

        # Receiver address
        df_receiver_address_raw = pd.read_excel(
            receipt_file, header=None, index_col=0, usecols="C:D", skiprows=2, nrows=6
        )
        df_receiver_address = df_receiver_address_raw.T.iloc[0]

        # Items
        df_items = pd.read_excel(receipt_file, header=9)
        numerics = df_items.select_dtypes(include=np.number).columns
        df_totals = df_items[numerics].sum()

        # Round numeric columns for ETA precision
        df_items[numerics] = df_items[numerics].round(5)

        # Totals
        totalSales = round(float(df_totals.get("salesTotal", 0)), 5)
        totalCommercialDiscount = round(float(df_totals.get("discount", 0)), 5)
        totalItemsDiscount = 0.0
        netAmount = round(float(df_totals.get("netTotal", 0)), 5)
        totalAmount = round(float(df_totals.get("totalAmount", 0)), 5)
        taxTotals = [{"taxType": "T1", "amount": round(float(df_totals.get("Tax", 0)), 5)}]

        # Build itemData (like Odoo version)
        itemData = []
        for i, item in df_items.iterrows():
            line = {
                "internalCode": str(item.get("internalCode", "")),
                "description": item.get("description", ""),
                "itemType": item.get("itemType", ""),
                "itemCode": str(item.get("itemCode", "")),
                "unitType": item.get("unitType", "EA"),
                "quantity": round(float(item.get("quantity", 1)), 5),
                "unitPrice": round(float(item.get("unitValue", 0)), 5),
                "netSale": round(float(item.get("netTotal", 0)), 5),
                "totalSale": round(float(item.get("salesTotal", 0)), 5),
                "total": round(float(item.get("totalAmount", 0)), 5),
                "commercialDiscountData": [],
                "itemDiscountData": [],
                "valueDifference": round(float(item.get("valueDifference", 0)), 5),
                "taxableItems": [
                    {
                        "taxType": "T1",
                        "amount": round(float(item.get("Tax", 0)), 5),
                        "subType": "V009",
                        "rate": 14,
                    }
                ],
            }
            itemData.append(line)
            print(f"[DEBUG] Added itemData line {i+1}: {line}")

        # Header (Odoo style)
        dateTimeIssued = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        receiptNumber = str(df_main.get("InternalID", ""))

        canonical_string = json.dumps(itemData, sort_keys=True)
        uuid_val = hashlib.sha256(canonical_string.encode("utf-8")).hexdigest()

        header = {
            "dateTimeIssued": dateTimeIssued,
            "receiptNumber": receiptNumber,
            "uuid": uuid_val,
            "previousUUID": "",
            "referenceOldUUID": "",
            "currency": "EGP",
            "exchangeRate": 1.0,
            "sOrderNameCode": "",
            "orderdeliveryMode": "",
            "grossWeight": 0.0,
            "netWeight": 0.0,
        }

        # Document type
        documentType = {"receiptType": "S", "typeVersion": "1.2"}

        # Seller
        seller = {
            "rin": str(df_main.get("issuerId", "")),
            "companyTradeName": df_main.get("issuerName", ""),
            "branchCode": str(df_issuer_address.get("كود الفرع", "")),
            "branchAddress": {
                "country": df_issuer_address.get("الدولة", ""),
                "governate": df_issuer_address.get("المحافظة", ""),
                "regionCity": df_issuer_address.get("المدينة", ""),
                "street": df_issuer_address.get("الشارع", ""),
                "buildingNumber": str(df_issuer_address.get("رقم المبنى", "")),
                "postalCode": "",
                "floor": "",
                "room": "",
                "landmark": "",
                "additionalInformation": "",
            },
            "deviceSerialNumber": "123",
            "syndicateLicenseNumber": "",
            "activityCode": str(df_main.get("Activity code", "")),
        }

        # Buyer
        buyer = {
            "type": "B",
            "id": str(df_main.get("receiverId", "")),
            "name": df_main.get("receiverName", ""),
            "mobileNumber": "",
            "paymentNumber": "",
        }

        # Discounts, contractor, beneficiary
        extraReceiptDiscountData = []
        contractor = {"name": "", "amount": 0.0, "rate": 0.0}
        beneficiary = {"amount": 0.0, "rate": 0.0}

        # Final document
        document = {
            "header": header,
            "documentType": documentType,
            "seller": seller,
            "buyer": buyer,
            "itemData": itemData,
            "totalSales": totalSales,
            "totalCommercialDiscount": totalCommercialDiscount,
            "totalItemsDiscount": totalItemsDiscount,
            "extraReceiptDiscountData": extraReceiptDiscountData,
            "netAmount": netAmount,
            "feesAmount": 0.0,
            "totalAmount": totalAmount,
            "taxTotals": taxTotals,
            "paymentMethod": "C",
            "adjustment": 0.0,
            "contractor": contractor,
            "beneficiary": beneficiary,
        }

        # Write unsigned file for C# signer
        unsigned_file = "./c#_signer/SourceDocumentJson.json"
        json.dump(document, open(unsigned_file, "w", encoding="utf-8"), indent=4, ensure_ascii=False)
        print(f"[DEBUG] Unsigned payload written to {unsigned_file}")

        subprocess.run(["c#_signer\\SubmitInvoices.bat"])
        print("[DEBUG] SubmitInvoices.bat executed")

        with open("./c#_signer/Cades.txt", "r") as f:
            signature = f.read()

        if len(signature) < 20:
            print("[DEBUG] Signature invalid. Using typeVersion=0.9")
            document["documentType"]["typeVersion"] = "0.9"
            signatures = []
        else:
            signed_file = "./c#_signer/FullSignedDocument.json"
            signed_content = json.load(open(signed_file, "r", encoding="utf-8"))

            # ✅ Unwrap if "documents" key exists
            if "documents" in signed_content:
                document = signed_content["documents"][0]
            else:
                document = signed_content

            signatures = [{"signatureType": "I", "value": signature}]

        # ETA expects top-level "receipts"
        payload = {"receipts": [document]}

        print("[DEBUG] JSON body sent to API (receipt):")
        print(json.dumps(payload, indent=2, ensure_ascii=False))

        url = "https://api.preprod.invoicing.eta.gov.eg/api/v1/receiptsubmissions"
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}

        print(f"[DEBUG] Sending request to {url}")
        response = requests.post(url, headers=headers, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"))

        print(f"[DEBUG] Response status: {response.status_code}")
        print(f"[DEBUG] Response headers: {response.headers}")
        print(f"[DEBUG] Response text: {response.text}")

        try:
            print("[DEBUG] Response JSON:")
            print(json.dumps(response.json(), indent=2, ensure_ascii=False))
        except Exception:
            print("[DEBUG] Response is not valid JSON.")

        print(f"[DEBUG] upload_receipt completed successfully for {receipt_file}")

    except Exception as e:
        print(f"[ERROR] Upload failed for {receipt_file}: {e}")
        print("=" * 40)


if __name__ == "__main__":
    upload_dir = "D:/mrksht/Work/ErrorX/Egypt-tax-invoice-api/upload"
    credentials_file = "tax_api_erp_credentials.txt"

    abs_upload_dir = os.path.abspath(upload_dir)
    print(f"[DEBUG] Starting upload process.")
    print(f"[DEBUG] Current working directory: {os.getcwd()}")
    print(f"[DEBUG] Upload directory (resolved): {abs_upload_dir}")

    try:
        all_files = glob.glob(f"{upload_dir}/*.xlsx")
        files = [f for f in all_files if not os.path.basename(f).startswith("~$")]
        print(f"[DEBUG] Found {len(files)} Excel files: {files}")
    except Exception as e:
        print(f"[ERROR] Problem while searching for Excel files: {e}")
        sys.exit(1)

    for file in files:
        print("=" * 40)
        print(f"[DEBUG] Trying to upload {os.path.abspath(file)} ...")
        try:
            if "receipt" in os.path.basename(file).lower():
                token = get_token(credentials_file, "EReceiptAPI")
                upload_receipt(file, token)
                print(f"[DEBUG] Receipt file {file} uploaded successfully.")
            else:
                token = get_token(credentials_file, "InvoicingAPI")
                upload_doc(file)
                print(f"[DEBUG] Invoice file {file} uploaded successfully.")
        except Exception as e:
            print(f"[ERROR] Upload failed for {file}: {e}")
        print("=" * 40)
