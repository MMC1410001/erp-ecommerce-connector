from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import os
import requests
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import json

load_dotenv()

API_KEY = os.getenv("API_KEY")
API_SECRET = os.getenv("API_SECRET")
ERP_URL = os.getenv("ERP_URL")  # e.g., "https://api.example.com"

if not all([API_KEY, API_SECRET, ERP_URL]):
    raise RuntimeError("Missing API_KEY, API_SECRET or ERP_URL in env")

auth_header = {"Authorization": f"token {API_KEY}:{API_SECRET}"}

app = FastAPI(title="Customer Support APIs")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class MobileRequest(BaseModel):
    mobile_number: str

@app.post("/customer-lookup/")
async def customer_lookup(data: MobileRequest):
    url = f"{ERP_URL}/api/resource/Customer Details"

    # These must be strings containing JSON arrays!
    params = {
        "fields": '["name","customer_name", "mobile_number", "email", "address"]',
        "filters": f'[["Customer Details","mobile_number","=","{data.mobile_number}"]]'
    }

    resp = requests.get(url, params=params, headers=auth_header)

    if resp.status_code != 200:
        raise HTTPException(
            status_code=resp.status_code,
            detail=f"Frappe API error: {resp.text}"
        )

    result = resp.json().get("data", [])
    if not result:
        return {"message": "Unregistered"}

    customer = result[0]
    return {"message": "Success", **customer}


class CustomerRequest(BaseModel):
    customer_id: str

def clean_order(order: dict) -> dict:
    # Fields to omit from parent order
    omit_parent = {"owner", "creation", "modified", "modified_by", "docstatus", "idx", "doctype"}
    cleaned = {k: v for k, v in order.items() if k not in omit_parent}

    # Clean each product_info child by removing similar metadata
    cleaned_child = []
    omit_child = {"name","owner", "creation", "modified", "modified_by", "docstatus", "idx", "parent", "parentfield", "parenttype", "doctype"}
    for item in cleaned.get("product_info", []):
        cleaned_item = {k: v for k, v in item.items() if k not in omit_child}
        cleaned_child.append(cleaned_item)
    cleaned["product_info"] = cleaned_child

    return cleaned

@app.post("/orders-by-customer/")
async def get_orders(data: CustomerRequest):
    # Step 1: Fetch relevant orders
    params = {
        "fields": json.dumps([
            "name", "customer", "customer_name", "order_placed_date",
            "order_dispatch_date", "order_delivery_date", "order_status",
            "total_amount", "order_delivery_charges", "grand_total",
            "delivery_address", "payment_status"
        ]),
        "filters": json.dumps([["Order Details", "customer", "=", data.customer_id]]),
        "order_by": "order_placed_date asc"
    }
    resp = requests.get(f"{ERP_URL}/api/resource/Order Details", params=params, headers=auth_header)
    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=f"Frappe API error: {resp.text}")

    orders = resp.json().get("data", [])
    if not orders:
        return {"message": "No orders."}
    cleaned_orders = []

    # Step 2: Fetch each order's full data and clean it
    for ord in orders:
        detail_resp = requests.get(f"{ERP_URL}/api/resource/Order Details/{ord['name']}", headers=auth_header)
        if detail_resp.status_code != 200:
            raise HTTPException(status_code=detail_resp.status_code, detail=f"Error retrieving order {ord['name']}: {detail_resp.text}")
        full_order = detail_resp.json().get("data", {})
        cleaned_orders.append(clean_order(full_order))

    return {"message": "Success", "orders": cleaned_orders}


# class ComplaintRequest(BaseModel):
#     complaint_id: str
#     customer_id: str
#     transcript: str

# @app.post("/submit-complaint/")
# async def submit_complaint(payload: ComplaintRequest):
#     # Here, you might process or store the data as needed
#     return {"message": "Success"}


# class SubmitComplaintRequest(BaseModel):
#     complaint_id: str
#     customer_id: str
#     transcript: str

# @app.post("/submit-complaint/")
# async def submit_complaint(data: SubmitComplaintRequest):
#     """
#     Create a fresh Complaint Details record with three fields:
#       - complaint_id
#       - customer_id
#       - complaint_summary  (from 'transcript')
#     """
#     payload = {
#         "complaint_details": data.complaint_id,
#         "customer_id": data.customer_id,
#         "complaint_summary": data.transcript,
#     }

#     print(f"Submitting complaint: {payload}")
#     resp = requests.post(
#         f"{ERP_URL}/api/resource/Complaint Details",
#         headers={**auth_header, "Content-Type": "application/json"},
#         json=payload,
#         timeout=10,
#     )

#     # Frappe typically returns 200 or 201 with {"data": {...}}
#     if resp.status_code not in (200, 201):
#         raise HTTPException(status_code=resp.status_code, detail=f"Frappe API error: {resp.text}")

#     doc = resp.json().get("data", {})
#     return {"message": "Success", "name": doc.get("name"), "data": doc}


class SubmitComplaintRequest(BaseModel):
    complaint_id: str
    customer_id: str
    complaint_summary: str
    complaint_type: str
    assigned_to: str
    complaint_date: str
    resolution_date: str
    order_details: str
    channel: str
    priority: str

@app.post("/submit-complaint/")
async def submit_complaint(data: SubmitComplaintRequest):
    payload = {
        "complaint_id": data.complaint_id,
        "customer_details": data.customer_id,
        "complaint_summary": data.complaint_summary,
        "complaint_type": data.complaint_type,
        "assigned_to": data.assigned_to,
        "complaint_date": data.complaint_date,
        "resolution_date": data.resolution_date,
        "order_details": data.order_details,
        "channel": data.channel,
        "priority": data.priority,
    }

    print(f"Submitting complaint: {payload}")
    resp = requests.post(
        f"{ERP_URL}/api/resource/Complaint Details",
        headers={**auth_header, "Content-Type": "application/json"},
        json=payload,
        timeout=10,
    )

    if resp.status_code not in (200, 201):
        raise HTTPException(status_code=resp.status_code, detail=f"Frappe API error: {resp.text}")

    doc = resp.json().get("data", {})
    return {"message": "Success", "name": doc.get("name"), "data": doc}