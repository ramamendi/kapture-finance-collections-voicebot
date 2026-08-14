from fastapi import FastAPI
from pydantic import BaseModel
from datetime import datetime
import uuid

from backend.data import (
    CUSTOMERS,
    VERIFICATION_SESSIONS,
    CALL_DISPOSITIONS,
    PTP_RECORDS,
    PAYMENT_LINKS,
    ESCALATIONS,
)

app = FastAPI(
    title="Kapture Collections Mock API",
    description="Mock backend for Maya Voice AI Collections Agent",
    version="1.0.0",
)


# =========================================================
# ROOT
# =========================================================

@app.get("/")
def root():
    return {
        "status": "running",
        "service": "Kapture Collections Mock API"
    }


# =========================================================
# HEALTH CHECK
# =========================================================

@app.get("/health")
def health():
    return {
        "status": "healthy"
    }


# =========================================================
# VERIFY CUSTOMER
# =========================================================

class VerificationRequest(BaseModel):
    account_id: str
    verification_code: str


@app.post("/verify_customer")
def verify_customer(request: VerificationRequest):

    customer = CUSTOMERS.get(request.account_id)

    if not customer:
        return {
            "verified": False,
            "message": "Customer account not found."
        }

    # Check verification code
    if request.verification_code not in customer["verification_codes"]:
        return {
            "verified": False,
            "account_id": request.account_id,
            "message": "Verification failed. Incorrect verification code."
        }

    # Generate verification token
    verification_token = str(uuid.uuid4())

    # Store authenticated session
    VERIFICATION_SESSIONS[verification_token] = {
        "account_id": request.account_id,
        "verified": True,
        "customer_name": customer["customer_name"],
    }

    return {
        "verified": True,
        "account_id": request.account_id,
        "customer_name": customer["customer_name"],
        "verification_token": verification_token,
        "message": "Identity verified successfully."
    }


# =========================================================
# GET ACCOUNT DETAILS
# =========================================================

class AccountDetailsRequest(BaseModel):
    account_id: str
    verification_token: str


@app.post("/get_account_details")
def get_account_details(request: AccountDetailsRequest):

    # Check verification session
    session = VERIFICATION_SESSIONS.get(
        request.verification_token
    )

    # No valid token
    if not session:
        return {
            "authorized": False,
            "message": "Authentication required before accessing account details."
        }

    # Make sure token belongs to requested account
    if session["account_id"] != request.account_id:
        return {
            "authorized": False,
            "message": "Verification token does not match this account."
        }

    # Get customer
    customer = CUSTOMERS.get(request.account_id)

    if not customer:
        return {
            "authorized": False,
            "message": "Customer account not found."
        }

    # Authorized response
    return {
        "authorized": True,
        "account_id": customer["account_id"],
        "customer_name": customer["customer_name"],
        "loan_type": customer["loan_type"],
        "overdue_amount": customer["overdue_amount"],
        "days_past_due": customer["days_past_due"],
    }
# =========================================================
# LOG PROMISE TO PAY
# =========================================================

class PTPRequest(BaseModel):
    account_id: str
    verification_token: str
    ptp_date: str
    amount: float


@app.post("/log_promise_to_pay")
def log_promise_to_pay(request: PTPRequest):

    # Verify authentication
    session = VERIFICATION_SESSIONS.get(
        request.verification_token
    )

    if not session:
        return {
            "success": False,
            "message": "Authentication required."
        }

    # Prevent token/account mismatch
    if session["account_id"] != request.account_id:
        return {
            "success": False,
            "message": "Verification token does not match account."
        }

    # Create PTP record
    ptp_id = f"PTP-{uuid.uuid4().hex[:8].upper()}"

    record = {
        "ptp_id": ptp_id,
        "account_id": request.account_id,
        "ptp_date": request.ptp_date,
        "amount": request.amount,
        "created_at": datetime.utcnow().isoformat(),
    }

    PTP_RECORDS.append(record)

    return {
        "success": True,
        "ptp_id": ptp_id,
        "account_id": request.account_id,
        "ptp_date": request.ptp_date,
        "amount": request.amount,
        "message": "Promise-to-pay recorded successfully."
    }
# =========================================================
# SEND PAYMENT LINK
# =========================================================

class PaymentLinkRequest(BaseModel):
    account_id: str
    verification_token: str
    channel: str


@app.post("/send_payment_link")
def send_payment_link(request: PaymentLinkRequest):

    session = VERIFICATION_SESSIONS.get(
        request.verification_token
    )

    if not session:
        return {
            "success": False,
            "message": "Authentication required."
        }

    if session["account_id"] != request.account_id:
        return {
            "success": False,
            "message": "Verification token does not match account."
        }

    if request.channel not in ["SMS", "WhatsApp", "BOTH"]:
        return {
            "success": False,
            "message": "Invalid channel."
        }

    link_id = f"LINK-{uuid.uuid4().hex[:8].upper()}"

    payment_link = {
        "link_id": link_id,
        "account_id": request.account_id,
        "channel": request.channel,
        "status": "SENT",
        "created_at": datetime.utcnow().isoformat(),
    }

    PAYMENT_LINKS.append(payment_link)

    return {
        "success": True,
        "link_id": link_id,
        "channel": request.channel,
        "message": f"Payment link sent successfully via {request.channel}."
    }
# =========================================================
# MARK DISPOSITION
# =========================================================

class DispositionRequest(BaseModel):
    account_id: str
    verification_token: str
    status: str
    notes: str = ""


@app.post("/mark_disposition")
def mark_disposition(request: DispositionRequest):

    session = VERIFICATION_SESSIONS.get(
        request.verification_token
    )

    if not session:
        return {
            "success": False,
            "message": "Authentication required."
        }

    if session["account_id"] != request.account_id:
        return {
            "success": False,
            "message": "Verification token does not match account."
        }

    allowed_statuses = [
        "PTP_AGREED",
        "ALREADY_PAID",
        "DISPUTED",
        "HARDSHIP_ESCALATED",
        "WRONG_PERSON",
        "DO_NOT_CALL",
        "NO_RESPONSE",
    ]

    if request.status not in allowed_statuses:
        return {
            "success": False,
            "message": "Invalid disposition status."
        }

    disposition = {
        "account_id": request.account_id,
        "status": request.status,
        "notes": request.notes,
        "timestamp": datetime.utcnow().isoformat(),
    }

    CALL_DISPOSITIONS.append(disposition)

    return {
        "success": True,
        "status": request.status,
        "message": "Call disposition recorded successfully."
    }
# =========================================================
# ESCALATE TO HUMAN AGENT
# =========================================================

class EscalationRequest(BaseModel):
    account_id: str
    verification_token: str
    reason: str


@app.post("/escalate_to_agent")
def escalate_to_agent(request: EscalationRequest):

    session = VERIFICATION_SESSIONS.get(
        request.verification_token
    )

    if not session:
        return {
            "success": False,
            "message": "Authentication required."
        }

    if session["account_id"] != request.account_id:
        return {
            "success": False,
            "message": "Verification token does not match account."
        }

    escalation_id = f"ESC-{uuid.uuid4().hex[:8].upper()}"

    escalation = {
        "escalation_id": escalation_id,
        "account_id": request.account_id,
        "reason": request.reason,
        "status": "PENDING",
        "created_at": datetime.utcnow().isoformat(),
    }

    ESCALATIONS.append(escalation)

    return {
        "success": True,
        "escalation_id": escalation_id,
        "reason": request.reason,
        "message": "Request escalated to a human agent."
    }