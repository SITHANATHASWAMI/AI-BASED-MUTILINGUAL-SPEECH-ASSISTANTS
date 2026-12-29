"""Realistic multilingual telecom seed data for VoxTel MySQL database."""

from __future__ import annotations

CUSTOMERS = [
    {
        "account_number": "VX-1001",
        "full_name": "Aarav Sharma",
        "phone_number": "+919820112233",
        "email": "aarav.sharma@example.com",
        "preferred_language": "hi-IN",
        "city": "Mumbai",
        "segment": "Postpaid",
    },
    {
        "account_number": "VX-1002",
        "full_name": "Priya Nair",
        "phone_number": "+919840223344",
        "email": "priya.nair@example.com",
        "preferred_language": "ta-IN",
        "city": "Chennai",
        "segment": "Postpaid",
    },
    {
        "account_number": "VX-1003",
        "full_name": "Karthik Reddy",
        "phone_number": "+919866334455",
        "email": "karthik.reddy@example.com",
        "preferred_language": "te-IN",
        "city": "Hyderabad",
        "segment": "Fiber + Mobile",
    },
    {
        "account_number": "VX-1004",
        "full_name": "Elena Garcia",
        "phone_number": "+34612345678",
        "email": "elena.garcia@example.com",
        "preferred_language": "es-ES",
        "city": "Madrid",
        "segment": "Global Roaming",
    },
    {
        "account_number": "VX-1005",
        "full_name": "Rohan Kulkarni",
        "phone_number": "+919845556677",
        "email": "rohan.kulkarni@example.com",
        "preferred_language": "en-IN",
        "city": "Bengaluru",
        "segment": "Prepaid",
    },
]

SERVICE_PACKAGES = [
    {
        "package_code": "PK-BASIC-299",
        "name": "VoxTel Starter 5G",
        "category": "Prepaid",
        "monthly_price": 299.00,
        "currency": "INR",
        "data_gb": 42.0,
        "voice_minutes": "Unlimited",
        "sms_count": "100/day",
        "validity_days": 28,
        "roaming_included": False,
        "description": "Budget-friendly 5G prepaid pack with 1.5 GB/day high-speed data, unlimited domestic calls, and free hello tunes.",
        "features_json": ["1.5 GB/day 5G data", "Unlimited local & STD calls", "100 SMS/day", "Free caller tune"],
        "is_active": True,
    },
    {
        "package_code": "PK-PLUS-599",
        "name": "VoxTel Smart Postpaid 75",
        "category": "Postpaid",
        "monthly_price": 599.00,
        "currency": "INR",
        "data_gb": 75.0,
        "voice_minutes": "Unlimited",
        "sms_count": "100/day",
        "validity_days": 30,
        "roaming_included": False,
        "description": "Popular postpaid plan with 75 GB monthly data, 200 GB data rollover, unlimited calls, and 1 OTT subscription.",
        "features_json": ["75 GB monthly 5G data", "Up to 200 GB rollover", "Unlimited voice calls", "1 OTT app included"],
        "is_active": True,
    },
    {
        "package_code": "PK-PRO-999",
        "name": "VoxTel Family Max 5G",
        "category": "Postpaid",
        "monthly_price": 999.00,
        "currency": "INR",
        "data_gb": 150.0,
        "voice_minutes": "Unlimited",
        "sms_count": "Unlimited",
        "validity_days": 30,
        "roaming_included": True,
        "description": "Family bundle with 150 GB shared data, 2 free add-on SIMs, unlimited voice/SMS, priority support, and 2 OTT bundles.",
        "features_json": ["150 GB shared data", "2 free family SIMs", "National roaming free", "2 OTT bundles + Priority Care"],
        "is_active": True,
    },
    {
        "package_code": "PK-ROAM-1499",
        "name": "VoxTel Global Roam 10D",
        "category": "Roaming",
        "monthly_price": 1499.00,
        "currency": "INR",
        "data_gb": 10.0,
        "voice_minutes": "250 mins",
        "sms_count": "100 SMS",
        "validity_days": 10,
        "roaming_included": True,
        "description": "International roaming pack covering 110+ countries including USA, UK, EU, UAE, and Singapore with 10 GB data and 250 roaming minutes.",
        "features_json": ["110+ countries covered", "10 GB high-speed data", "250 incoming/outgoing mins", "Zero activation fee"],
        "is_active": True,
    },
    {
        "package_code": "PK-FIBER-799",
        "name": "VoxTel AirFiber 150 Mbps",
        "category": "Broadband",
        "monthly_price": 799.00,
        "currency": "INR",
        "data_gb": 3300.0,
        "voice_minutes": "Unlimited Landline",
        "sms_count": "N/A",
        "validity_days": 30,
        "roaming_included": False,
        "description": "Home Wi-Fi broadband with 150 Mbps symmetrical speeds, unlimited 3.3 TB fair-usage data, free Wi-Fi 6 router, and landline calling.",
        "features_json": ["150 Mbps speed", "3.3 TB monthly data", "Free Wi-Fi 6 router", "Same-day installation"],
        "is_active": True,
    },
]

SUBSCRIPTIONS = [
    {"account_number": "VX-1001", "package_code": "PK-PLUS-599", "status": "active", "start_date": "2026-06-01", "renewal_date": "2027-01-01", "data_used_gb": 48.2},
    {"account_number": "VX-1002", "package_code": "PK-PRO-999", "status": "active", "start_date": "2026-03-15", "renewal_date": "2027-01-15", "data_used_gb": 92.6},
    {"account_number": "VX-1003", "package_code": "PK-FIBER-799", "status": "active", "start_date": "2026-08-10", "renewal_date": "2027-01-10", "data_used_gb": 412.5},
    {"account_number": "VX-1004", "package_code": "PK-ROAM-1499", "status": "active", "start_date": "2026-12-18", "renewal_date": "2026-12-28", "data_used_gb": 3.4},
    {"account_number": "VX-1005", "package_code": "PK-BASIC-299", "status": "active", "start_date": "2026-12-05", "renewal_date": "2027-01-02", "data_used_gb": 29.8},
]

BILLS = [
    {
        "account_number": "VX-1001",
        "bill_number": "INV-2026-1201",
        "billing_period": "Dec 2026",
        "amount_due": 749.00,
        "amount_paid": 0.00,
        "currency": "INR",
        "due_date": "2027-01-05",
        "status": "unpaid",
        "line_items_json": [
            {"label": "Smart Postpaid 75 Rental", "amount": 599.00},
            {"label": "Extra 1 GB Booster Pack", "amount": 35.00},
            {"label": "GST (18%)", "amount": 115.00},
        ],
    },
    {
        "account_number": "VX-1001",
        "bill_number": "INV-2026-1101",
        "billing_period": "Nov 2026",
        "amount_due": 706.82,
        "amount_paid": 706.82,
        "currency": "INR",
        "due_date": "2026-12-05",
        "status": "paid",
        "line_items_json": [
            {"label": "Smart Postpaid 75 Rental", "amount": 599.00},
            {"label": "GST (18%)", "amount": 107.82},
        ],
    },
    {
        "account_number": "VX-1002",
        "bill_number": "INV-2026-1202",
        "billing_period": "Dec 2026",
        "amount_due": 1178.82,
        "amount_paid": 0.00,
        "currency": "INR",
        "due_date": "2027-01-12",
        "status": "unpaid",
        "line_items_json": [
            {"label": "Family Max 5G Rental", "amount": 999.00},
            {"label": "GST (18%)", "amount": 179.82},
        ],
    },
    {
        "account_number": "VX-1003",
        "bill_number": "INV-2026-1203",
        "billing_period": "Dec 2026",
        "amount_due": 1442.82,
        "amount_paid": 0.00,
        "currency": "INR",
        "due_date": "2027-01-08",
        "status": "overdue",
        "line_items_json": [
            {"label": "AirFiber 150 Mbps Rental", "amount": 799.00},
            {"label": "Late Payment Fee", "amount": 100.00},
            {"label": "Voice Add-on", "amount": 324.00},
            {"label": "GST (18%)", "amount": 219.82},
        ],
    },
    {
        "account_number": "VX-1004",
        "bill_number": "INV-2026-1204",
        "billing_period": "Dec 2026",
        "amount_due": 1768.82,
        "amount_paid": 0.00,
        "currency": "INR",
        "due_date": "2027-01-15",
        "status": "unpaid",
        "line_items_json": [
            {"label": "Global Roam 10D Pack", "amount": 1499.00},
            {"label": "GST (18%)", "amount": 269.82},
        ],
    },
    {
        "account_number": "VX-1005",
        "bill_number": "INV-2026-1205",
        "billing_period": "Dec 2026",
        "amount_due": 299.00,
        "amount_paid": 299.00,
        "currency": "INR",
        "due_date": "2026-12-05",
        "status": "paid",
        "line_items_json": [
            {"label": "Starter 5G Prepaid Recharge", "amount": 299.00},
        ],
    },
]

COMPLAINTS = [
    {
        "account_number": "VX-1001",
        "ticket_number": "CMP-44021",
        "category": "Network",
        "subject": "Intermittent 5G signal inside Bandra West office",
        "description": "Data speed drops to 3G/4G indoors between 2 PM and 6 PM on weekdays.",
        "status": "in_progress",
        "priority": "high",
        "assigned_team": "RF Network Ops - Mumbai",
        "resolution_note": "Tower optimization scheduled for 26 Dec 2026; temporary carrier aggregation boost applied.",
    },
    {
        "account_number": "VX-1002",
        "ticket_number": "CMP-44089",
        "category": "Billing",
        "subject": "OTT activation link not received",
        "description": "Upgraded to Family Max 5G last week, still waiting for second OTT bundle coupon SMS.",
        "status": "open",
        "priority": "medium",
        "assigned_team": "Digital Benefits Desk",
        "resolution_note": "Queued for automated SMS resend within 24 hours.",
    },
    {
        "account_number": "VX-1003",
        "ticket_number": "CMP-44105",
        "category": "Broadband",
        "subject": "Evening latency spikes on AirFiber",
        "description": "Ping rises above 140 ms during video calls between 8 PM and 10 PM.",
        "status": "in_progress",
        "priority": "high",
        "assigned_team": "Broadband NOC - Hyderabad",
        "resolution_note": "Technician visit confirmed for tomorrow between 10 AM and 12 PM.",
    },
    {
        "account_number": "VX-1004",
        "ticket_number": "CMP-44140",
        "category": "Roaming",
        "subject": "Roaming SMS delayed in Spain",
        "description": "Bank OTP SMS takes 2-3 minutes to arrive on partner network.",
        "status": "resolved",
        "priority": "medium",
        "assigned_team": "Global Roaming Support",
        "resolution_note": "Switched preferred PLMN profile remotely; please restart handset.",
    },
]

KB_DOCUMENTS = [
    {
        "doc_key": "kb_billing_cycle",
        "title": "Billing Cycle, Due Dates & Payment Options",
        "category": "billing",
        "language": "en",
        "content": (
            "VoxTel postpaid bills are generated on the 1st or 15th of every month depending on your activation date. "
            "Payment is due 15 days after bill generation. Customers can pay via UPI, credit/debit card, net banking, "
            "VoxTel mobile app, or any VoxTel retail store. Late payments incur a INR 100 fee after the grace period of 3 days. "
            "Instant payment confirmation SMS is delivered within 5 minutes."
        ),
        "tags_json": ["bill", "payment", "due date", "late fee", "gst", "upi", "invoice"],
    },
    {
        "doc_key": "kb_bill_dispute",
        "title": "Bill Dispute & Refund Policy",
        "category": "billing",
        "language": "en",
        "content": (
            "If you notice an unexpected charge, duplicate deduction, or overcharge on your VoxTel bill, you can raise a billing dispute "
            "within 30 days of the invoice date. Verified overcharges are refunded to the original payment method or credited to the next "
            "invoice within 5 to 7 business days. Complex disputes or amounts above INR 500 should be escalated to a Billing Specialist human agent."
        ),
        "tags_json": ["dispute", "refund", "overcharge", "wrong bill", "duplicate", "extra charge"],
    },
    {
        "doc_key": "kb_plans_overview",
        "title": "VoxTel 5G Mobile & Broadband Plans Overview",
        "category": "packages",
        "language": "en",
        "content": (
            "VoxTel offers Starter 5G Prepaid at INR 299 (1.5 GB/day for 28 days), Smart Postpaid 75 at INR 599 (75 GB + 200 GB rollover + 1 OTT), "
            "Family Max 5G at INR 999 (150 GB shared + 2 free family SIMs + 2 OTTs + free national roaming), "
            "Global Roam 10D at INR 1499 (10 GB + 250 mins in 110+ countries), and AirFiber 150 Mbps Broadband at INR 799 (3.3 TB data + Wi-Fi 6 router)."
        ),
        "tags_json": ["plan", "package", "recharge", "offer", "5g", "postpaid", "prepaid", "fiber", "price"],
    },
    {
        "doc_key": "kb_plan_upgrade",
        "title": "Upgrading or Changing Your Service Package",
        "category": "packages",
        "language": "en",
        "content": (
            "Postpaid customers can upgrade their plan anytime with pro-rated billing starting the next day. "
            "Downgrades take effect on the next billing cycle date with zero penalty if you have completed 90 days on the current plan. "
            "Data rollover balances up to 200 GB remain intact when upgrading between Smart Postpaid and Family Max plans."
        ),
        "tags_json": ["upgrade", "downgrade", "change plan", "switch package", "activate"],
    },
    {
        "doc_key": "kb_roaming",
        "title": "International Roaming Activation & Troubleshooting",
        "category": "roaming",
        "language": "en",
        "content": (
            "Activate international roaming at least 2 hours before departure using the VoxTel app or by choosing Global Roam 10D (INR 1499). "
            "Covers 110+ countries including USA, UK, EU, UAE, Japan, and Singapore. Ensure Data Roaming is toggled ON in phone settings and "
            "restart the phone after landing. For delayed OTP SMS abroad, select automatic network selection or request a PLMN reset."
        ),
        "tags_json": ["roaming", "international", "travel", "abroad", "otp", "global roam"],
    },
    {
        "doc_key": "kb_complaints_sla",
        "title": "Complaint Tracking & Resolution SLAs",
        "category": "complaints",
        "language": "en",
        "content": (
            "Network and signal complaints carry a target resolution SLA of 24 hours (high priority) to 48 hours (standard). "
            "Broadband technician visits are dispatched within 24 hours. Billing issues take up to 3 business days. "
            "Every registered complaint receives a unique ticket number (format CMP-XXXXX) and live SMS updates at each status change."
        ),
        "tags_json": ["complaint", "ticket", "status", "sla", "network", "slow", "call drop", "outage"],
    },
    {
        "doc_key": "kb_esim_mnp",
        "title": "eSIM Activation, SIM Replacement & Number Portability (MNP)",
        "category": "general",
        "language": "en",
        "content": (
            "To replace a lost or damaged SIM, visit any VoxTel store with a government photo ID (Aadhaar/Passport). Replacement costs INR 50 and "
            "activates within 2 hours. eSIM activation is free and completes in 30 minutes via QR code after email verification. "
            "To port your number (MNP), send SMS 'PORT <10-digit number>' to 1900 to receive a Unique Porting Code (UPC)."
        ),
        "tags_json": ["sim", "esim", "kyc", "port", "mnp", "lost sim", "replacement", "store"],
    },
    {
        "doc_key": "kb_handover_policy",
        "title": "Human Agent Escalation & Multilingual Support Hours",
        "category": "escalation",
        "language": "en",
        "content": (
            "Live human customer care specialists are available 24x7 for urgent network outages and lost SIM blocking, and from 7 AM to 11 PM "
            "in English, Hindi, Tamil, Telugu, Kannada, Bengali, Spanish, and French. Requests involving billing disputes, legal complaints, "
            "repeated unresolved issues, or direct agent requests are immediately transferred with the full conversation transcript."
        ),
        "tags_json": ["agent", "human", "representative", "escalate", "callback", "supervisor", "manager"],
    },
    {
        "doc_key": "kb_network_troubleshooting",
        "title": "Mobile Internet, 5G & Broadband Troubleshooting Guide",
        "category": "network",
        "language": "en",
        "content": (
            "If your mobile internet or 5G data is not working: 1) Toggle Airplane Mode ON for 15 seconds then OFF to refresh tower registration. "
            "2) Verify mobile data and 5G/4G preferred network type are enabled and check remaining data balance. "
            "3) Reset APN settings to 'voxtel.net' and restart your handset. "
            "For AirFiber/broadband outages, reboot the Wi-Fi 6 router for 30 seconds and check LOS/internet indicator lights. "
            "If the issue persists, VoxTel registers a high-priority NOC complaint ticket with a 24-hour SLA."
        ),
        "tags_json": ["internet", "not working", "slow", "wifi", "5g", "signal", "apn", "network", "troubleshoot", "outage", "router"],
    },
    {
        "doc_key": "kb_package_validity",
        "title": "Data Packages, Plan Validity & Rollover Policy",
        "category": "packages",
        "language": "en",
        "content": (
            "Starter 5G Prepaid (INR 299) is valid for 28 days with 1.5 GB/day (42 GB total). "
            "Smart Postpaid 75 (INR 599) and Family Max 5G (INR 999) follow a 30-day billing cycle with up to 200 GB unused data rollover. "
            "Global Roam 10D (INR 1499) is valid for 10 days across 110+ countries. "
            "AirFiber 150 Mbps (INR 799) has a 30-day cycle with 3300 GB high-speed data. "
            "Active plan renewal dates and remaining data are retrieved directly from your live account subscription."
        ),
        "tags_json": ["validity", "expire", "expiry", "renewal", "rollover", "days", "balance", "cycle", "package"],
    },
]
