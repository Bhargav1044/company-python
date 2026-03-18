from flask import Flask, request, jsonify, render_template
from supabase import create_client
from config import SUPABASE_URL, SUPABASE_KEY
from datetime import datetime
import re
import calendar

app = Flask(__name__)
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# ─── Constants ───────────────────────────────────────────────────────────────

VALID_EXCEPTIONS = [
    "Filed by client",
    "The client has exited",
    "GST No. Cancelled",
    "NA"
]

FORM3B_EXCEPTIONS = VALID_EXCEPTIONS + ["Credit", "Challan saved", "Nil"]

ARN_PATTERN = re.compile(r'^[A-Za-z0-9]{15}$')

ALL_QUARTERS = [
    "April to June",
    "July to September",
    "October to December",
    "January to March"
]


# ─── Utility Functions ──────────────────────────────────────────────────────

def is_valid_arn(arn, exceptions=None):
    """Check if ARN matches 15-char alphanumeric or is an allowed exception."""
    if exceptions is None:
        exceptions = VALID_EXCEPTIONS
    return bool(ARN_PATTERN.match(arn)) or arn in exceptions


def parse_month_year(value):
    """Parse 'Month YYYY' string into (year, month_index) tuple."""
    if not value:
        return None
    try:
        parts = value.strip().split(" ")
        if len(parts) != 2:
            return None
        month_name, year_str = parts
        month_names = {name: i for i, name in enumerate(calendar.month_name) if name}
        month_idx = month_names.get(month_name)
        if month_idx is None:
            return None
        return (int(year_str), month_idx)
    except (ValueError, KeyError):
        return None


def get_month_range(from_str, to_str):
    """Expand 'April 2025' → 'March 2026' into list of 'Month YYYY' strings."""
    from_parsed = parse_month_year(from_str)
    to_parsed = parse_month_year(to_str)
    if not from_parsed or not to_parsed:
        return []

    from_year, from_month = from_parsed
    to_year, to_month = to_parsed

    months = []
    cur_year, cur_month = from_year, from_month
    while (cur_year, cur_month) <= (to_year, to_month):
        month_name = calendar.month_name[cur_month]
        months.append(f"{month_name} {cur_year}")
        cur_month += 1
        if cur_month > 12:
            cur_month = 1
            cur_year += 1
    return months


def parse_quarter(quarter_str):
    """Parse 'April to June 2025' into (quarter_index, fiscal_year)."""
    if not quarter_str:
        return None
    match = re.match(r'^(.*?)\s+(\d{4})$', quarter_str.strip())
    if not match:
        return None
    name = match.group(1).strip()
    year = int(match.group(2))
    if name not in ALL_QUARTERS:
        return None
    idx = ALL_QUARTERS.index(name)
    # January to March belongs to the previous fiscal year
    if name == "January to March":
        year = year - 1
    return (idx, year)


def get_quarter_range(from_str, to_str):
    """Expand quarter range into list of 'Quarter YYYY' strings."""
    from_parsed = parse_quarter(from_str)
    to_parsed = parse_quarter(to_str)
    if not from_parsed or not to_parsed:
        return []

    from_idx, from_year = from_parsed
    to_idx, to_year = to_parsed

    quarters = []
    cur_idx, cur_year = from_idx, from_year
    while (cur_year, cur_idx) <= (to_year, to_idx):
        label_year = cur_year + 1 if ALL_QUARTERS[cur_idx] == "January to March" else cur_year
        quarters.append(f"{ALL_QUARTERS[cur_idx]} {label_year}")
        cur_idx += 1
        if cur_idx >= len(ALL_QUARTERS):
            cur_idx = 0
            cur_year += 1
    return quarters


def format_date(date_str):
    """Convert date string to dd-Month-yyyy format."""
    if not date_str:
        return None
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        return dt.strftime("%d-%B-%Y")
    except (ValueError, TypeError):
        return date_str


def error_response(message, status=400):
    return jsonify({"success": False, "message": message}), status


def success_response(message, data=None):
    resp = {"success": True, "message": message}
    if data is not None:
        resp["data"] = data
    return jsonify(resp)


# ─── Page Route ──────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


# ─── Dashboard Stats ────────────────────────────────────────────────────────

@app.route("/api/stats/<table_name>", methods=["GET"])
def get_stats(table_name):
    """Return row count for a given table."""
    allowed = ["gstr1_form3b", "gstr9_9c", "cmp08", "gstr4"]
    if table_name not in allowed:
        return error_response("Invalid table name.", 404)
    try:
        result = supabase.table(table_name).select("*", count="exact").execute()
        return jsonify({"success": True, "count": result.count if result.count is not None else len(result.data)})
    except Exception:
        return jsonify({"success": False, "count": 0})


# ═══════════════════════════════════════════════════════════════════════════
# 1. ADD NEW DATA TO MASTER FILE (GSTR1 & Form 3B + GSTR9)
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/master/add", methods=["POST"])
def add_master_data():
    """
    Mirrors: addedNewDataToMasterFile()
    Adds client data to gstr1_form3b (with month expansion) and gstr9_9c.
    """
    data = request.json
    required = ["name", "gst_no", "id", "password", "concern_person",
                 "contact_no", "email_id", "periodicity", "start_month", "end_month"]

    for field in required:
        if not data.get(field):
            return error_response(f"Field '{field}' is required.")

    gst_no = data["gst_no"]
    static_data = {
        "name": data["name"],
        "gst_no": gst_no,
        "id": data["id"],
        "password": data["password"],
        "concern_person": data["concern_person"],
        "contact_no": data["contact_no"],
        "email_id": data["email_id"],
        "periodicity": data["periodicity"]
    }

    month_list = get_month_range(data["start_month"], data["end_month"])
    if not month_list:
        return error_response("Invalid From/To month format. Use 'Month YYYY' (e.g. 'April 2025').")

    # Check duplicates in gstr1_form3b
    existing_gstr1 = supabase.table("gstr1_form3b").select("gst_no").eq("gst_no", gst_no).execute()
    duplicate_gstr1 = len(existing_gstr1.data) > 0

    # Check duplicates in gstr9_9c
    existing_gstr9 = supabase.table("gstr9_9c").select("gst_no").eq("gst_no", gst_no).execute()
    duplicate_gstr9 = len(existing_gstr9.data) > 0

    inserted_gstr1 = False
    inserted_gstr9 = False

    # Insert into gstr1_form3b (one row per month)
    if not duplicate_gstr1:
        rows = []
        for month in month_list:
            row = {**static_data, "month": month}
            rows.append(row)
        supabase.table("gstr1_form3b").insert(rows).execute()
        inserted_gstr1 = True

    # Insert into gstr9_9c (single row, no month column)
    if not duplicate_gstr9:
        supabase.table("gstr9_9c").insert(static_data).execute()
        inserted_gstr9 = True

    if inserted_gstr1 and inserted_gstr9:
        return success_response("New data entered successfully in both sheets.")
    elif inserted_gstr1:
        return success_response("Data entered in GSTR1 & Form 3B only. GST No. already exists in GSTR9 & 9C.")
    elif inserted_gstr9:
        return success_response("Data entered in GSTR9 & 9C only. GST No. already exists in GSTR1 & Form 3B.")
    else:
        return error_response("This GST No. already exists in both tables. No data was added.")


# ═══════════════════════════════════════════════════════════════════════════
# 2. SEARCH MASTER DATA
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/master/search", methods=["GET"])
def search_master_data():
    """
    Mirrors: SearchDataToMasterFile()
    Search by GST No. across gstr1_form3b and gstr9_9c, return first match.
    """
    gst_no = request.args.get("gst_no", "").strip()
    if not gst_no:
        return error_response("Please enter a GST number.")

    # Search gstr1_form3b first
    result = supabase.table("gstr1_form3b").select("*").eq("gst_no", gst_no).limit(1).execute()
    if result.data:
        return success_response("Found in GSTR1 & Form 3B.", data=result.data[0])

    # Search gstr9_9c
    result = supabase.table("gstr9_9c").select("*").eq("gst_no", gst_no).limit(1).execute()
    if result.data:
        return success_response("Found in GSTR9 & 9C.", data=result.data[0])

    return error_response("GST number not found in either table.")


# ═══════════════════════════════════════════════════════════════════════════
# 3. UPDATE MASTER DATA
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/master/update", methods=["PUT"])
def update_master_data():
    """
    Mirrors: EnterDataToMasterFile()
    Update all rows matching the GST No. in gstr1_form3b and gstr9_9c.
    """
    data = request.json
    gst_no = data.get("gst_no", "").strip()
    if not gst_no:
        return error_response("Please enter a GST number.")

    update_fields = {
        "name": data.get("name"),
        "gst_no": data.get("gst_no"),
        "id": data.get("id"),
        "password": data.get("password"),
        "concern_person": data.get("concern_person"),
        "contact_no": data.get("contact_no"),
        "email_id": data.get("email_id"),
        "periodicity": data.get("periodicity")
    }
    # Remove None values
    update_fields = {k: v for k, v in update_fields.items() if v is not None}

    match_found = False

    # Update gstr1_form3b
    existing = supabase.table("gstr1_form3b").select("gst_no").eq("gst_no", gst_no).execute()
    if existing.data:
        supabase.table("gstr1_form3b").update(update_fields).eq("gst_no", gst_no).execute()
        match_found = True

    # Update gstr9_9c
    existing = supabase.table("gstr9_9c").select("gst_no").eq("gst_no", gst_no).execute()
    if existing.data:
        supabase.table("gstr9_9c").update(update_fields).eq("gst_no", gst_no).execute()
        match_found = True

    if match_found:
        return success_response("Data updated successfully.")
    else:
        return error_response("GST number not found in either table.")


# ═══════════════════════════════════════════════════════════════════════════
# 4. ADD NEW DATA TO CMP-08 / GSTR4
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/cmp08/add", methods=["POST"])
def add_cmp08_data():
    """
    Mirrors: addedNewDataToCMP08MasterFile()
    Adds client data to cmp08 (with quarter expansion) and gstr4.
    """
    data = request.json
    required = ["name", "gst_no", "id", "password", "concern_person",
                 "contact_no", "email_id", "periodicity", "start_quarter", "end_quarter"]

    for field in required:
        if not data.get(field):
            return error_response(f"Field '{field}' is required.")

    gst_no = data["gst_no"]
    static_data = {
        "name": data["name"],
        "gst_no": gst_no,
        "id": data["id"],
        "password": data["password"],
        "concern_person": data["concern_person"],
        "contact_no": data["contact_no"],
        "email_id": data["email_id"],
        "periodicity": data["periodicity"]
    }

    quarter_list = get_quarter_range(data["start_quarter"], data["end_quarter"])
    if not quarter_list:
        return error_response("Invalid quarter format. Use e.g. 'April to June 2025'.")

    # Check duplicates
    existing_cmp = supabase.table("cmp08").select("gst_no").eq("gst_no", gst_no).execute()
    duplicate_cmp = len(existing_cmp.data) > 0

    existing_gstr4 = supabase.table("gstr4").select("gst_no").eq("gst_no", gst_no).execute()
    duplicate_gstr4 = len(existing_gstr4.data) > 0

    inserted_cmp = False
    inserted_gstr4 = False

    # Insert into cmp08 (one row per quarter)
    if not duplicate_cmp:
        rows = []
        for q in quarter_list:
            row = {**static_data, "quarter": q}
            rows.append(row)
        supabase.table("cmp08").insert(rows).execute()
        inserted_cmp = True

    # Insert into gstr4 (single row)
    if not duplicate_gstr4:
        supabase.table("gstr4").insert(static_data).execute()
        inserted_gstr4 = True

    if inserted_cmp and inserted_gstr4:
        return success_response("New data entered successfully in both sheets.")
    elif inserted_cmp:
        return success_response("Data entered in CMP-08 only. GSTIN already exists in GSTR4.")
    elif inserted_gstr4:
        return success_response("Data entered in GSTR4 only. GSTIN already exists in CMP-08.")
    else:
        return error_response("This GSTIN already exists in both tables. No data was added.")


# ═══════════════════════════════════════════════════════════════════════════
# 5. SEARCH CMP-08 / GSTR4 DATA
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/cmp08/search", methods=["GET"])
def search_cmp08_data():
    """
    Mirrors: searchdataCMP_08masterdatafile()
    Search by GST No. across cmp08 and gstr4.
    """
    gst_no = request.args.get("gst_no", "").strip().upper()
    if not gst_no:
        return error_response("Please enter a GST number.")

    result = supabase.table("cmp08").select("*").eq("gst_no", gst_no).limit(1).execute()
    if result.data:
        return success_response("Found in CMP-08.", data=result.data[0])

    result = supabase.table("gstr4").select("*").eq("gst_no", gst_no).limit(1).execute()
    if result.data:
        return success_response("Found in GSTR4.", data=result.data[0])

    return error_response("GST Number not found in CMP-08 or GSTR4.")


# ═══════════════════════════════════════════════════════════════════════════
# 6. UPDATE CMP-08 / GSTR4 DATA
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/cmp08/update", methods=["PUT"])
def update_cmp08_data():
    """
    Mirrors: enterdatatoCMP_08masterdatafile()
    Update all rows matching GST No. in cmp08 and gstr4.
    """
    data = request.json
    gst_no = data.get("gst_no", "").strip().upper()
    if not gst_no:
        return error_response("GST Number is empty.")

    update_fields = {
        "name": data.get("name"),
        "gst_no": data.get("gst_no"),
        "id": data.get("id"),
        "password": data.get("password"),
        "concern_person": data.get("concern_person"),
        "contact_no": data.get("contact_no"),
        "email_id": data.get("email_id"),
        "periodicity": data.get("periodicity")
    }
    update_fields = {k: v for k, v in update_fields.items() if v is not None}

    updated = False

    existing = supabase.table("cmp08").select("gst_no").eq("gst_no", gst_no).execute()
    if existing.data:
        supabase.table("cmp08").update(update_fields).eq("gst_no", gst_no).execute()
        updated = True

    existing = supabase.table("gstr4").select("gst_no").eq("gst_no", gst_no).execute()
    if existing.data:
        supabase.table("gstr4").update(update_fields).eq("gst_no", gst_no).execute()
        updated = True

    if updated:
        return success_response("Data updated successfully.")
    else:
        return error_response("GST Number not found in CMP-08 or GSTR4 for update.")


# ═══════════════════════════════════════════════════════════════════════════
# 7. GSTR1 ARN No. & Date
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/arn/gstr1", methods=["POST"])
def gstr1_arn():
    """
    Mirrors: GSTR1ARNNoAndDate()
    Update GSTR1 ARN No. & Filing Date for a specific GST + Month combination.
    """
    data = request.json
    gst_no = data.get("gst_no", "").strip()
    month = data.get("month", "").strip()
    arn_no = data.get("arn_no", "").strip()
    filing_date = data.get("filing_date", "").strip()

    if not all([gst_no, month, arn_no, filing_date]):
        return error_response("All fields (GST No., Month, ARN No., Filing Date) are required.")

    # Validate ARN format
    if not is_valid_arn(arn_no):
        return error_response("ARN No. is not valid.")

    # Check if ARN already exists (non-exception)
    if arn_no not in VALID_EXCEPTIONS:
        dup = supabase.table("gstr1_form3b").select("gstr1_arn_no").eq("gstr1_arn_no", arn_no).execute()
        if dup.data:
            return error_response("This ARN number already exists in the ARN table.")

    # Check if GST No. exists at all
    gst_rows = supabase.table("gstr1_form3b").select("*").eq("gst_no", gst_no).execute()
    if not gst_rows.data:
        return error_response("This GST No. does not exist.")

    # Find matching GST + Month row
    match = supabase.table("gstr1_form3b").select("*").eq("gst_no", gst_no).eq("month", month).execute()
    if not match.data:
        return error_response("Matching GST No. and Month not found.")

    row = match.data[0]
    row_id = row.get("id") if "id" in row and row["id"] != gst_no else None

    # Check if an 'id' primary key column exists; if not use composite match
    formatted_date = format_date(filing_date)

    # Update using GST + Month match
    supabase.table("gstr1_form3b").update({
        "gstr1_arn_no": arn_no,
        "gstr1_filing_date": formatted_date
    }).eq("gst_no", gst_no).eq("month", month).execute()

    return success_response("Data has been saved successfully.")


# ═══════════════════════════════════════════════════════════════════════════
# 8. FORM 3B ARN No. & Date
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/arn/form3b", methods=["POST"])
def form3b_arn():
    """
    Mirrors: Form3BARNNoAndDate()
    Update Form 3B ARN No. & Filing Date for a specific GST + Month combination.
    """
    data = request.json
    gst_no = data.get("gst_no", "").strip()
    month = data.get("month", "").strip()
    arn_no = data.get("arn_no", "").strip()
    filing_date = data.get("filing_date", "").strip()

    if not all([gst_no, month, arn_no, filing_date]):
        return error_response("All fields (GST No., Month, ARN No., Filing Date) are required.")

    # Validate ARN format
    if not is_valid_arn(arn_no, FORM3B_EXCEPTIONS):
        return error_response("ARN No. is not valid.")

    # Check duplicate ARN (non-exception)
    if arn_no not in FORM3B_EXCEPTIONS:
        dup = supabase.table("gstr1_form3b").select("form3b_arn_no").eq("form3b_arn_no", arn_no).execute()
        if dup.data:
            return error_response("This ARN number already exists in the ARN table.")

    # Find matching GST + Month
    match = supabase.table("gstr1_form3b").select("*").eq("gst_no", gst_no).eq("month", month).execute()
    if not match.data:
        return error_response("This GST No. and Month combination does not exist.")

    formatted_date = format_date(filing_date)

    supabase.table("gstr1_form3b").update({
        "form3b_arn_no": arn_no,
        "form3b_filing_date": formatted_date
    }).eq("gst_no", gst_no).eq("month", month).execute()

    return success_response("Data has been saved successfully.")


# ═══════════════════════════════════════════════════════════════════════════
# 9. CMP-08 ARN No. & Date
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/arn/cmp08", methods=["POST"])
def cmp08_arn():
    """
    Mirrors: CMP08ARNNoAndDate()
    Update CMP-08 ARN No. & Filing Date for a specific GST + Quarter combination.
    """
    data = request.json
    gst_no = data.get("gst_no", "").strip()
    quarter = data.get("quarter", "").strip()
    arn_no = data.get("arn_no", "").strip()
    filing_date = data.get("filing_date", "").strip()

    if not all([gst_no, quarter, arn_no, filing_date]):
        return error_response("All fields (GST No., Quarter, ARN No., Filing Date) are required.")

    # Validate ARN
    if not is_valid_arn(arn_no):
        return error_response("ARN No. is not valid.")

    # Check duplicate ARN (non-exception)
    if arn_no not in VALID_EXCEPTIONS:
        dup_check = supabase.table("cmp08").select("cmp08_arn_no").eq("cmp08_arn_no", arn_no).execute()
        if dup_check.data:
            return error_response("This ARN number already exists in the ARN table.")

    # Check GST No. exists
    gst_rows = supabase.table("cmp08").select("gst_no").eq("gst_no", gst_no).execute()
    if not gst_rows.data:
        return error_response("This GST No. does not exist.")

    # Find matching GST + Quarter
    match = supabase.table("cmp08").select("*").eq("gst_no", gst_no).eq("quarter", quarter).execute()
    if not match.data:
        return error_response("Quarter does not match for this GST No.")

    formatted_date = format_date(filing_date)

    supabase.table("cmp08").update({
        "cmp08_arn_no": arn_no,
        "cmp08_filing_date": formatted_date
    }).eq("gst_no", gst_no).eq("quarter", quarter).execute()

    return success_response("Data has been saved successfully.")


# ═══════════════════════════════════════════════════════════════════════════
# 10. GSTR9 & 9C ARN No. & Date
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/arn/gstr9", methods=["POST"])
def gstr9_arn():
    """
    Mirrors: GSTR9And9CARNNoAndDate()
    Update GSTR9 and/or GSTR9C ARN No. & Filing Dates for a specific GST No.
    """
    data = request.json
    gst_no = data.get("gst_no", "").strip()

    if not gst_no:
        return error_response("Please enter GST No.")

    gstr9_arn_no = data.get("gstr9_arn_no", "").strip()
    gstr9_date = data.get("gstr9_filing_date", "").strip()
    gstr9c_arn_no = data.get("gstr9c_arn_no", "").strip()
    gstr9c_date = data.get("gstr9c_filing_date", "").strip()

    if not any([gstr9_arn_no, gstr9_date, gstr9c_arn_no, gstr9c_date]):
        return error_response("Please enter data for either GSTR-9 or GSTR-9C.")

    # Check GST No. exists
    gst_rows = supabase.table("gstr9_9c").select("*").eq("gst_no", gst_no).execute()
    if not gst_rows.data:
        return error_response("This GST No. does not exist.")

    update_fields = {}

    # GSTR9 block
    if gstr9_arn_no or gstr9_date:
        if not gstr9_arn_no or not gstr9_date:
            return error_response("Both GSTR-9 ARN No. and Filing Date are required.")
        if not is_valid_arn(gstr9_arn_no):
            return error_response("GSTR-9 ARN No. is not valid.")
        # Duplicate check
        if gstr9_arn_no not in VALID_EXCEPTIONS:
            dup = supabase.table("gstr9_9c").select("gstr9_arn_no").eq("gstr9_arn_no", gstr9_arn_no).execute()
            if dup.data:
                return error_response("This GSTR-9 ARN number already exists.")
        update_fields["gstr9_arn_no"] = gstr9_arn_no
        update_fields["gstr9_filing_date"] = format_date(gstr9_date)

    # GSTR9C block
    if gstr9c_arn_no or gstr9c_date:
        if not gstr9c_arn_no or not gstr9c_date:
            return error_response("Both GSTR-9C ARN No. and Filing Date are required.")
        if not is_valid_arn(gstr9c_arn_no):
            return error_response("GSTR-9C ARN No. is not valid.")
        # Duplicate check
        if gstr9c_arn_no not in VALID_EXCEPTIONS:
            dup = supabase.table("gstr9_9c").select("gstr9c_arn_no").eq("gstr9c_arn_no", gstr9c_arn_no).execute()
            if dup.data:
                return error_response("This GSTR-9C ARN number already exists.")
        update_fields["gstr9c_arn_no"] = gstr9c_arn_no
        update_fields["gstr9c_filing_date"] = format_date(gstr9c_date)

    supabase.table("gstr9_9c").update(update_fields).eq("gst_no", gst_no).execute()
    return success_response("Data has been saved successfully.")


# ═══════════════════════════════════════════════════════════════════════════
# 11. GSTR4 ARN No. & Date
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/arn/gstr4", methods=["POST"])
def gstr4_arn():
    """
    Mirrors: GSTR4ARNNoAndDate()
    Update GSTR4 ARN No. & Filing Date for a specific GST No.
    """
    data = request.json
    gst_no = data.get("gst_no", "").strip()
    arn_no = data.get("arn_no", "").strip()
    filing_date = data.get("filing_date", "").strip()

    if not gst_no:
        return error_response("Please enter GST No.")

    # Check GST No. exists
    gst_rows = supabase.table("gstr4").select("*").eq("gst_no", gst_no).execute()
    if not gst_rows.data:
        return error_response("This GST No. does not exist.")

    # Validate ARN
    if arn_no and not is_valid_arn(arn_no):
        return error_response("ARN No. is not valid.")

    # Duplicate ARN check
    if arn_no and arn_no not in VALID_EXCEPTIONS:
        dup = supabase.table("gstr4").select("gstr4_arn_no").eq("gstr4_arn_no", arn_no).execute()
        if dup.data:
            return error_response("This ARN number already exists in the ARN table.")

    update_fields = {}
    if arn_no:
        update_fields["gstr4_arn_no"] = arn_no
    if filing_date:
        update_fields["gstr4_filing_date"] = format_date(filing_date)

    if not update_fields:
        return error_response("No ARN or Filing Date provided.")

    supabase.table("gstr4").update(update_fields).eq("gst_no", gst_no).execute()
    return success_response("Data has been saved successfully.")


# ═══════════════════════════════════════════════════════════════════════════
# 12. VIEW DATA TABLES
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/view/<table_name>", methods=["GET"])
def view_data(table_name):
    """
    Fetch all rows from the specified table.
    """
    allowed = ["gstr1_form3b", "gstr9_9c", "cmp08", "gstr4"]
    if table_name not in allowed:
        return error_response("Invalid table name.", 404)
    
    try:
        # Fetching all rows; Supabase defaults limit to 1000 so we might need ranges if larger, but this is fine for now
        result = supabase.table(table_name).select("*").execute()
        return success_response("Data fetched successfully.", data=result.data)
    except Exception as e:
        return error_response(f"Error fetching data: {str(e)}")


# ─── Run ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app.run(debug=True, port=5000)
