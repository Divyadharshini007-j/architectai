import json
import re

DOMAIN_RULES = {
    "hospital": {
        "er_required_entities": ["Patient", "Doctor", "Appointment", "Department", "Prescription"],
        "usecase_required_actors": ["Patient", "Doctor", "Admin", "Nurse"],
        "usecase_required_cases": ["Register Patient", "Schedule Appointment", "Prescribe Medicine"],
        "db_required_tables": ["patients", "doctors", "appointments", "departments"],
        "class_required_classes": ["Patient", "Doctor", "Appointment", "Department"],
        "sequence_required_actors": ["Patient", "Doctor", "System"],
    },
    "ecommerce": {
        "er_required_entities": ["User", "Product", "Order", "Cart", "Payment"],
        "usecase_required_actors": ["Customer", "Admin", "Seller"],
        "usecase_required_cases": ["Browse Products", "Add to Cart", "Place Order", "Make Payment"],
        "db_required_tables": ["users", "products", "orders", "payments"],
        "class_required_classes": ["User", "Product", "Order", "Cart"],
        "sequence_required_actors": ["Customer", "System", "Payment"],
    },
    "library": {
        "er_required_entities": ["Book", "Member", "Librarian", "Loan", "Category"],
        "usecase_required_actors": ["Member", "Librarian", "Admin"],
        "usecase_required_cases": ["Search Book", "Issue Book", "Return Book"],
        "db_required_tables": ["books", "members", "loans", "categories"],
        "class_required_classes": ["Book", "Member", "Loan", "Librarian"],
        "sequence_required_actors": ["Member", "Librarian", "System"],
    },
    "university": {
        "er_required_entities": ["Student", "Faculty", "Course", "Department", "Enrollment"],
        "usecase_required_actors": ["Student", "Faculty", "Admin"],
        "usecase_required_cases": ["Enroll Course", "View Grades", "Submit Assignment"],
        "db_required_tables": ["students", "faculty", "courses", "enrollments"],
        "class_required_classes": ["Student", "Faculty", "Course", "Department"],
        "sequence_required_actors": ["Student", "Faculty", "System"],
    },
    "banking": {
        "er_required_entities": ["Customer", "Account", "Transaction", "Branch", "Loan"],
        "usecase_required_actors": ["Customer", "Bank Manager", "Teller"],
        "usecase_required_cases": ["Open Account", "Transfer Money", "Apply Loan"],
        "db_required_tables": ["customers", "accounts", "transactions", "loans"],
        "class_required_classes": ["Customer", "Account", "Transaction", "Loan"],
        "sequence_required_actors": ["Customer", "Bank", "System"],
    },
    "food_delivery": {
        "er_required_entities": ["Customer", "Restaurant", "Order", "DeliveryAgent", "Menu"],
        "usecase_required_actors": ["Customer", "Restaurant Owner", "Delivery Agent", "Admin"],
        "usecase_required_cases": ["Place Order", "Track Order", "Make Payment", "Rate Order"],
        "db_required_tables": ["customers", "restaurants", "orders", "delivery_agents"],
        "class_required_classes": ["Customer", "Restaurant", "Order", "DeliveryAgent"],
        "sequence_required_actors": ["Customer", "Restaurant", "DeliveryAgent"],
    },
    "hotel": {
        "er_required_entities": ["Guest", "Room", "Booking", "Staff", "Payment"],
        "usecase_required_actors": ["Guest", "Receptionist", "Manager"],
        "usecase_required_cases": ["Book Room", "Check In", "Check Out", "Make Payment"],
        "db_required_tables": ["guests", "rooms", "bookings", "payments"],
        "class_required_classes": ["Guest", "Room", "Booking", "Staff"],
        "sequence_required_actors": ["Guest", "Receptionist", "System"],
    },
    "pharmacy": {
        "er_required_entities": ["Medicine", "Customer", "Prescription", "Pharmacist", "Supplier"],
        "usecase_required_actors": ["Customer", "Pharmacist", "Doctor", "Supplier"],
        "usecase_required_cases": ["Buy Medicine", "Verify Prescription", "Reorder Stock"],
        "db_required_tables": ["medicines", "customers", "prescriptions", "suppliers"],
        "class_required_classes": ["Medicine", "Customer", "Prescription", "Pharmacist"],
        "sequence_required_actors": ["Customer", "Pharmacist", "System"],
    },
    "school": {
        "er_required_entities": ["Student", "Teacher", "Class", "Subject", "Attendance"],
        "usecase_required_actors": ["Student", "Teacher", "Principal", "Parent"],
        "usecase_required_cases": ["Mark Attendance", "Assign Homework", "View Results"],
        "db_required_tables": ["students", "teachers", "classes", "attendance"],
        "class_required_classes": ["Student", "Teacher", "Class", "Subject"],
        "sequence_required_actors": ["Student", "Teacher", "System"],
    },
    "airline": {
        "er_required_entities": ["Passenger", "Flight", "Booking", "Seat", "Airport"],
        "usecase_required_actors": ["Passenger", "Airline Staff", "Admin"],
        "usecase_required_cases": ["Search Flight", "Book Ticket", "Check In", "Cancel Booking"],
        "db_required_tables": ["passengers", "flights", "bookings", "seats"],
        "class_required_classes": ["Passenger", "Flight", "Booking", "Seat"],
        "sequence_required_actors": ["Passenger", "Staff", "System"],
    },
    "gym": {
        "er_required_entities": ["Member", "Trainer", "Equipment", "Membership", "Schedule"],
        "usecase_required_actors": ["Member", "Trainer", "Admin"],
        "usecase_required_cases": ["Join Gym", "Book Session", "View Schedule", "Renew Membership"],
        "db_required_tables": ["members", "trainers", "memberships", "schedules"],
        "class_required_classes": ["Member", "Trainer", "Equipment", "Membership"],
        "sequence_required_actors": ["Member", "Trainer", "System"],
    },
    "parking": {
        "er_required_entities": ["Vehicle", "ParkingSlot", "Driver", "Payment", "Booking"],
        "usecase_required_actors": ["Driver", "Parking Attendant", "Admin"],
        "usecase_required_cases": ["Book Slot", "Enter Parking", "Exit Parking", "Pay Fee"],
        "db_required_tables": ["vehicles", "parking_slots", "bookings", "payments"],
        "class_required_classes": ["Vehicle", "ParkingSlot", "Driver", "Payment"],
        "sequence_required_actors": ["Driver", "Attendant", "System"],
    },
    "ride_sharing": {
        "er_required_entities": ["Rider", "Driver", "Trip", "Vehicle", "Payment"],
        "usecase_required_actors": ["Rider", "Driver", "Admin"],
        "usecase_required_cases": ["Book Ride", "Track Driver", "Make Payment", "Rate Driver"],
        "db_required_tables": ["riders", "drivers", "trips", "payments"],
        "class_required_classes": ["Rider", "Driver", "Trip", "Vehicle"],
        "sequence_required_actors": ["Rider", "Driver", "System"],
    },
    "restaurant": {
        "er_required_entities": ["Customer", "Table", "Order", "MenuItem", "Staff"],
        "usecase_required_actors": ["Customer", "Waiter", "Chef", "Manager"],
        "usecase_required_cases": ["View Menu", "Place Order", "Make Payment", "Reserve Table"],
        "db_required_tables": ["customers", "tables", "orders", "menu_items"],
        "class_required_classes": ["Customer", "Table", "Order", "MenuItem"],
        "sequence_required_actors": ["Customer", "Waiter", "Chef"],
    },
    "blood_bank": {
        "er_required_entities": ["Donor", "Blood", "Patient", "Hospital", "Staff"],
        "usecase_required_actors": ["Donor", "Patient", "Doctor", "Admin"],
        "usecase_required_cases": ["Register Donor", "Donate Blood", "Request Blood", "Check Availability"],
        "db_required_tables": ["donors", "blood_inventory", "patients", "requests"],
        "class_required_classes": ["Donor", "BloodInventory", "Patient", "Hospital"],
        "sequence_required_actors": ["Donor", "Staff", "System"],
    },
    "voting": {
        "er_required_entities": ["Voter", "Candidate", "Election", "Ballot", "Party"],
        "usecase_required_actors": ["Voter", "Candidate", "Election Commission", "Admin"],
        "usecase_required_cases": ["Register Voter", "Cast Vote", "View Results", "Nominate Candidate"],
        "db_required_tables": ["voters", "candidates", "elections", "ballots"],
        "class_required_classes": ["Voter", "Candidate", "Election", "Ballot"],
        "sequence_required_actors": ["Voter", "System", "Admin"],
    },
    "movie_booking": {
        "er_required_entities": ["Movie", "Customer", "Booking", "Seat", "Theatre"],
        "usecase_required_actors": ["Customer", "Admin", "Theatre Staff"],
        "usecase_required_cases": ["Browse Movies", "Book Ticket", "Select Seat", "Make Payment"],
        "db_required_tables": ["movies", "customers", "bookings", "seats", "theatres"],
        "class_required_classes": ["Movie", "Customer", "Booking", "Seat"],
        "sequence_required_actors": ["Customer", "System", "Staff"],
    },
    "hr": {
        "er_required_entities": ["Employee", "Department", "Payroll", "Attendance", "Leave"],
        "usecase_required_actors": ["Employee", "HR Manager", "Admin"],
        "usecase_required_cases": ["Apply Leave", "Process Payroll", "Track Attendance", "Performance Review"],
        "db_required_tables": ["employees", "departments", "payroll", "attendance", "leaves"],
        "class_required_classes": ["Employee", "Department", "Payroll", "Attendance"],
        "sequence_required_actors": ["Employee", "HR Manager", "System"],
    },
    "real_estate": {
        "er_required_entities": ["Property", "Buyer", "Seller", "Agent", "Listing"],
        "usecase_required_actors": ["Buyer", "Seller", "Agent", "Admin"],
        "usecase_required_cases": ["List Property", "Search Property", "Schedule Visit", "Make Offer"],
        "db_required_tables": ["properties", "buyers", "sellers", "agents", "listings"],
        "class_required_classes": ["Property", "Buyer", "Seller", "Agent"],
        "sequence_required_actors": ["Buyer", "Agent", "System"],
    },
    "freelance": {
        "er_required_entities": ["Freelancer", "Client", "Project", "Bid", "Payment"],
        "usecase_required_actors": ["Freelancer", "Client", "Admin"],
        "usecase_required_cases": ["Post Project", "Submit Bid", "Award Project", "Make Payment"],
        "db_required_tables": ["freelancers", "clients", "projects", "bids", "payments"],
        "class_required_classes": ["Freelancer", "Client", "Project", "Bid"],
        "sequence_required_actors": ["Freelancer", "Client", "System"],
    },
    "bus_booking": {
        "er_required_entities": ["Passenger", "Bus", "Route", "Booking", "Seat"],
        "usecase_required_actors": ["Passenger", "Driver", "Admin"],
        "usecase_required_cases": ["Search Route", "Book Seat", "Make Payment", "Cancel Booking"],
        "db_required_tables": ["passengers", "buses", "routes", "bookings", "seats"],
        "class_required_classes": ["Passenger", "Bus", "Route", "Booking"],
        "sequence_required_actors": ["Passenger", "System", "Driver"],
    },
    "online_exam": {
        "er_required_entities": ["Student", "Exam", "Question", "Answer", "Result"],
        "usecase_required_actors": ["Student", "Teacher", "Admin"],
        "usecase_required_cases": ["Create Exam", "Take Exam", "Submit Answers", "View Results"],
        "db_required_tables": ["students", "exams", "questions", "answers", "results"],
        "class_required_classes": ["Student", "Exam", "Question", "Result"],
        "sequence_required_actors": ["Student", "Teacher", "System"],
    },
    "social_media": {
        "er_required_entities": ["User", "Post", "Comment", "Follow", "Message"],
        "usecase_required_actors": ["User", "Admin", "Moderator"],
        "usecase_required_cases": ["Create Post", "Follow User", "Like Post", "Send Message"],
        "db_required_tables": ["users", "posts", "comments", "follows", "messages"],
        "class_required_classes": ["User", "Post", "Comment", "Message"],
        "sequence_required_actors": ["User", "System", "Moderator"],
    },
    "inventory": {
        "er_required_entities": ["Product", "Warehouse", "Supplier", "Stock", "PurchaseOrder"],
        "usecase_required_actors": ["Warehouse Manager", "Supplier", "Admin"],
        "usecase_required_cases": ["Add Product", "Update Stock", "Create Purchase Order", "Generate Report"],
        "db_required_tables": ["products", "warehouses", "suppliers", "purchase_orders"],
        "class_required_classes": ["Product", "Warehouse", "Supplier", "PurchaseOrder"],
        "sequence_required_actors": ["Manager", "System", "Supplier"],
    },
    "event_management": {
        "er_required_entities": ["Event", "Attendee", "Organizer", "Venue", "Registration"],
        "usecase_required_actors": ["Attendee", "Organizer", "Admin"],
        "usecase_required_cases": ["Create Event", "Register Attendee", "Book Venue", "Make Payment"],
        "db_required_tables": ["events", "attendees", "organizers", "venues", "registrations"],
        "class_required_classes": ["Event", "Attendee", "Organizer", "Venue"],
        "sequence_required_actors": ["Attendee", "Organizer", "System"],
    },
    "car_rental": {
        "er_required_entities": ["Customer", "Car", "Rental", "Branch", "Payment"],
        "usecase_required_actors": ["Customer", "Rental Agent", "Admin"],
        "usecase_required_cases": ["Search Car", "Book Car", "Return Car", "Make Payment"],
        "db_required_tables": ["customers", "cars", "rentals", "payments"],
        "class_required_classes": ["Customer", "Car", "Rental", "Payment"],
        "sequence_required_actors": ["Customer", "System", "Agent"],
    },
    "supermarket": {
        "er_required_entities": ["Product", "Customer", "Sale", "Supplier"],
        "usecase_required_actors": ["Customer", "Cashier", "Store Manager"],
        "usecase_required_cases": ["Scan Product", "Generate Bill", "Make Payment", "Update Stock"],
        "db_required_tables": ["products", "customers", "sales", "suppliers"],
        "class_required_classes": ["Product", "Customer", "Sale", "Supplier"],
        "sequence_required_actors": ["Customer", "Cashier", "System"],
    },
    "news_portal": {
        "er_required_entities": ["Article", "Category", "Comment", "User"],
        "usecase_required_actors": ["Reader", "Journalist", "Editor"],
        "usecase_required_cases": ["Write Article", "Publish Article", "Comment"],
        "db_required_tables": ["articles", "categories", "comments", "users"],
        "class_required_classes": ["Article", "Category", "Comment", "User"],
        "sequence_required_actors": ["Journalist", "Editor", "System"],
    },
    "courier": {
        "er_required_entities": ["Customer", "Shipment", "Parcel", "Courier"],
        "usecase_required_actors": ["Customer", "Courier", "Admin"],
        "usecase_required_cases": ["Book Shipment", "Track Parcel", "Update Status", "Make Payment"],
        "db_required_tables": ["customers", "shipments", "parcels", "couriers"],
        "class_required_classes": ["Customer", "Shipment", "Parcel", "Courier"],
        "sequence_required_actors": ["Customer", "Courier", "System"],
    },
}


def detect_domain(description: str) -> str:
    description_lower = description.lower()
    # spaces/punctuation removed, so "super market" still matches "supermarket"
    compact = re.sub(r"[^a-z0-9]", "", description_lower)

    # Each domain has (strong_keywords, weak_keywords)
    # Strong = 3 points each, weak = 1 point each, need >= 3 points to qualify
    domain_rules = {
        "blood_bank":    (["blood bank", "blood donation", "blood inventory", "blood type", "blood group", "transfusion"], ["donor", "blood"]),
        "voting":        (["voting system", "election system", "ballot", "vote casting", "voter registration", "electoral"], ["voter", "candidate", "election"]),
        "movie_booking": (["movie booking", "cinema booking", "film booking", "ticket booking cinema", "movie ticket", "seat booking cinema", "now showing"], ["movie", "cinema", "film", "screening"]),
        "hospital":      (["hospital management", "patient management", "medical system", "clinic management", "healthcare system"], ["hospital", "patient", "doctor", "nurse", "prescription", "diagnosis", "icu", "ward"]),
        "pharmacy":      (["pharmacy management", "drug store", "medicine store", "pharmacist", "pharmaceutical"], ["pharmacy", "medicine", "pharmacist", "drug", "prescription drug"]),
        "ecommerce":     (["ecommerce", "e-commerce", "online shop", "online store", "shopping platform"], ["shopping cart", "product catalog", "seller", "buyer", "wishlist"]),
        "food_delivery": (["food delivery", "meal delivery", "restaurant delivery", "online food"], ["delivery agent", "food order", "delivery tracking", "menu order"]),
        "library":       (["library management", "book catalog", "library system"], ["librarian", "book issue", "book return", "borrow book", "book loan"]),
        "university":    (["university management", "college management", "academic system", "lms system"], ["faculty", "enrollment", "semester", "curriculum", "academic"]),
        "banking":       (["banking system", "bank management", "online banking", "core banking"], ["bank account", "bank transaction", "loan application", "deposit", "withdraw", "branch manager"]),
        "hotel":         (["hotel management", "hotel booking", "resort management", "hotel reservation"], ["hotel", "room booking", "check-in", "check-out", "concierge"]),
        "school":        (["school management", "school system", "student management system"], ["teacher", "principal", "attendance", "homework", "grade book", "school"]),
        "airline":       (["airline system", "airline booking", "flight booking", "flight reservation", "airline management"], ["airline", "flight", "passenger", "boarding pass", "airport"]),
        "gym":           (["gym management", "fitness management", "gym system"], ["gym", "trainer", "workout", "membership plan", "fitness class"]),
        "parking":       (["parking management", "parking system", "smart parking", "parking lot management"], ["parking slot", "parking fee", "parking ticket", "vehicle entry"]),
        "ride_sharing":  (["ride sharing", "cab booking", "taxi app", "ride hailing", "uber like"], ["driver", "rider", "trip fare", "pickup", "dropoff"]),
        "restaurant":    (["restaurant management", "restaurant system", "dining system", "cafe management"], ["waiter", "chef", "table reservation", "menu item", "dine in"]),
        "hr":            (["hr management", "human resource", "employee management", "payroll system", "hrms"], ["employee", "payroll", "leave management", "department", "appraisal"]),
        "inventory":     (["inventory management", "stock management", "warehouse management", "supply chain"], ["stock level", "reorder", "warehouse", "supplier", "inventory"]),
        "real_estate":   (["real estate", "property management", "property listing", "house rental", "apartment booking"], ["property", "tenant", "landlord", "rent", "listing"]),
        "event_management": (["event management", "event booking", "event planning system", "conference management"], ["event", "attendee", "organizer", "venue booking", "registration"]),
        "freelance":     (["freelance platform", "freelancer", "gig platform", "freelance marketplace"], ["freelancer", "client project", "bid", "milestone", "gig"]),
        "bus_booking":   (["bus booking", "bus reservation", "bus management", "transport booking"], ["bus", "route", "seat booking", "bus ticket", "conductor"]),
        "car_rental":    (["car rental", "vehicle rental", "rent a car", "car hire"], ["rental car", "car booking", "driver license", "rental period"]),
        "supermarket":   (["supermarket", "grocery store", "retail store", "pos system"], ["cashier", "barcode", "grocery", "checkout", "shelf"]),
        "news_portal":   (["news portal", "news website", "news management", "content management"], ["article", "journalist", "editor", "publish", "news category"]),
        "social_media":  (["social media", "social network", "social platform"], ["post", "follow", "feed", "like", "comment", "friend request"]),
        "online_exam":   (["online exam", "examination system", "quiz system", "assessment system"], ["exam", "question bank", "result", "proctor", "test paper"]),
        "courier":       (["courier service", "delivery service", "parcel tracking", "logistics system"], ["parcel", "courier", "tracking", "shipment", "consignment"]),
    }

    best_domain = "generic"
    best_score = 0

    for domain, (strong, weak) in domain_rules.items():
        score = 0
        for kw in strong:
            if kw in description_lower or (len(kw) >= 8 and " " not in kw and "-" not in kw and kw in compact):
                score += 3
        for kw in weak:
            if kw in description_lower:
                score += 1
        if score > best_score and score >= 3:
            best_score = score
            best_domain = domain

    return best_domain


# ─── Fuzzy / synonym matching ────────────────────────────────────────────────
# Kept deliberately conservative: very generic words ("user", "person", "case",
# "order", "dr") are NOT used as synonyms, otherwise almost anything would pass.
SYNONYMS = {
    "doctor": ["physician", "surgeon", "specialist", "clinician"],
    "patient": ["client"],
    "customer": ["client", "buyer", "consumer", "shopper"],
    "employee": ["staff", "worker", "personnel", "associate"],
    "admin": ["administrator", "supervisor", "superuser"],
    "payment": ["transaction", "billing", "invoice"],
    "booking": ["reservation", "appointment"],
    "vehicle": ["car", "automobile", "bike", "truck", "van"],
}


def _as_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value)
    except (TypeError, ValueError):
        return str(value)


def _normalize(s: str) -> str:
    """'Delivery Agent' / 'delivery_agents' / 'DeliveryAgent' -> 'deliveryagent(s)'"""
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _singular(s: str) -> str:
    if len(s) > 4 and s.endswith("ies"):
        return s[:-3] + "y"
    if len(s) > 4 and s.endswith("s") and not s.endswith("ss"):
        return s[:-1]
    return s


def _output_tokens(output: str) -> set:
    """Whole-word tokens (camelCase and snake_case split, plurals added)."""
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", output)
    words = re.findall(r"[a-z0-9]+", spaced.lower())
    tokens = set(words)
    for w in words:
        tokens.add(_singular(w))
    return tokens


DIAGRAM_KEYS = {"er_diagram", "class_diagram", "sequence_diagram", "usecase_diagram"}


def _matches(item: str, output: str, tokens: set = None) -> bool:
    norm_item, norm_out = _normalize(item), _normalize(output)
    for a in {norm_item, _singular(norm_item)}:
        if a in norm_out or a in _singular(norm_out):
            return True
    key = item.lower().strip()
    if tokens is None:
        tokens = _output_tokens(output)
    for canonical, syns in SYNONYMS.items():
        if key == canonical or key in syns:
            # whole-word check, so "car" does not match "card"
            if canonical in tokens or any(s in tokens for s in syns):
                return True
    return False


# ─── Only count names that are really part of the diagram / schema ─────────
# Names inside comments, notes, titles or legends don't count, and for ER/class
# diagrams and SQL the names must be declared (entity/class/CREATE TABLE).
_NOTE_BLOCK = re.compile(r"(?ims)^\s*(note|legend|header|footer)\b[^\n:\"]*\n.*?^\s*end\s*\1\b[^\n]*")
_SKIP_LINE = re.compile(r"(?i)^(?:'|(?:note|title|caption|header|footer|legend)\b)")
_DECLARATION = re.compile(
    r"(?im)^\s*(?:abstract\s+class|abstract|class|interface|enum|entity|object|table|struct|record)\b[ \t]*([^{\n]*)")
_CREATE_TABLE = re.compile(r"(?i)create\s+table\s+(?:if\s+not\s+exists\s+)?([`\"\[]?[\w.]+)")
_METHOD = re.compile(r"(?m)^\s*(?:[+\-#~]\s*)?(?:\{(?:static|abstract|classifier)\}\s*)?[\w<>\[\], ]*?\w+\s*\([^)\n]*\)")


def _diagram_body(text: str) -> str:
    """PlantUML without comments, notes, titles and legends."""
    t = re.sub(r"(?s)/'.*?'/", "", text)
    t = _NOTE_BLOCK.sub("", t)
    return "\n".join(line for line in t.splitlines() if not _SKIP_LINE.match(line.strip()))


def _sql_body(text: str) -> str:
    """SQL without -- and /* */ comments."""
    return re.sub(r"--[^\n]*", "", re.sub(r"(?s)/\*.*?\*/", "", text))


def _declared_names(kind: str, text: str) -> list:
    if kind in ("er_diagram", "class_diagram"):
        return [m.group(1) for m in _DECLARATION.finditer(_diagram_body(text)) if m.group(1).strip()]
    if kind == "db_schema":
        return [m.group(1) for m in _CREATE_TABLE.finditer(_sql_body(text))]
    return []


def _meaningful_text(kind: str, text: str) -> str:
    if kind == "db_schema":
        return _sql_body(text)
    if kind in DIAGRAM_KEYS:
        return _diagram_body(text)
    return text


def _missing(required: list, kind: str, output: str) -> list:
    names = _declared_names(kind, output)
    if names:
        return [item for item in required if not any(_matches(item, n, _output_tokens(n)) for n in names)]
    body = _meaningful_text(kind, output)
    tokens = _output_tokens(body)
    return [item for item in required if not _matches(item, body, tokens)]


# ─── Structural checks (so "generic" domains no longer get a fake 4/4) ───────
GENERIC_NOTE = "No domain rules for this description — structural check only"


def _structure_issues(kind: str, text: str) -> list:
    t = _as_text(text).lower()
    issues = []
    if kind in DIAGRAM_KEYS:
        if "@startuml" not in t or "@enduml" not in t:
            issues.append("@startuml/@enduml block")
        elif kind == "class_diagram" and not _METHOD.search(_diagram_body(_as_text(text))):
            issues.append("methods in classes")
    elif kind == "db_schema":
        if "create table" not in t:
            issues.append("CREATE TABLE statements")
        else:
            if "primary key" not in t:
                issues.append("PRIMARY KEY")
            if t.count("create table") > 1 and "foreign key" not in t and "references" not in t:
                issues.append("FOREIGN KEY")
    return issues


def _generic_result(kind: str, output: str) -> dict:
    issues = _structure_issues(kind, output)
    score = max(0, 4 - len(issues))
    if issues:
        feedback = f"{GENERIC_NOTE}. Missing: {', '.join(issues)}"
    else:
        feedback = f"{GENERIC_NOTE}. Structure looks valid"
    return {"score": score, "missing": issues, "feedback": feedback}


def _domain_result(kind: str, output: str, domain: str, rule_key: str, noun: str) -> dict:
    output = _as_text(output)
    if domain == "generic" or domain not in DOMAIN_RULES:
        return _generic_result(kind, output)
    required = DOMAIN_RULES[domain].get(rule_key, [])
    missing = _missing(required, kind, output)
    issues = _structure_issues(kind, output)
    all_missing = issues + missing
    score = max(0, 4 - len(all_missing))
    parts = []
    if issues:
        parts.append(f"Structure problems: {', '.join(issues)}")
    if missing:
        parts.append(f"Missing {noun}: {', '.join(missing)}")
    feedback = " | ".join(parts) if parts else f"All required {noun} present"
    return {"score": score, "missing": all_missing, "feedback": feedback}


def validate_er_diagram(er_diagram: str, domain: str) -> dict:
    return _domain_result("er_diagram", er_diagram, domain, "er_required_entities", "entities")


def validate_class_diagram(class_diagram: str, domain: str) -> dict:
    return _domain_result("class_diagram", class_diagram, domain, "class_required_classes", "classes")


def validate_sequence_diagram(sequence_diagram: str, domain: str) -> dict:
    return _domain_result("sequence_diagram", sequence_diagram, domain, "sequence_required_actors", "actors")


def validate_db_schema(db_schema: str, domain: str) -> dict:
    return _domain_result("db_schema", db_schema, domain, "db_required_tables", "tables")


def validate_usecase_diagram(usecase_diagram: str, domain: str) -> dict:
    usecase_diagram = _as_text(usecase_diagram)
    if domain == "generic" or domain not in DOMAIN_RULES:
        return _generic_result("usecase_diagram", usecase_diagram)
    rules = DOMAIN_RULES[domain]
    missing_actors = _missing(rules.get("usecase_required_actors", []), "usecase_diagram", usecase_diagram)
    missing_cases = _missing(rules.get("usecase_required_cases", []), "usecase_diagram", usecase_diagram)
    issues = _structure_issues("usecase_diagram", usecase_diagram)
    score = max(0, 4 - (len(issues) + len(missing_actors) + len(missing_cases)))
    parts = []
    if issues:
        parts.append(f"Structure problems: {', '.join(issues)}")
    if missing_actors:
        parts.append(f"Missing actors: {', '.join(missing_actors)}")
    if missing_cases:
        parts.append(f"Missing use cases: {', '.join(missing_cases)}")
    feedback = " | ".join(parts) if parts else "All required actors and use cases present"
    return {
        "score": score,
        "missing": issues,
        "missing_actors": missing_actors,
        "missing_cases": missing_cases,
        "feedback": feedback,
    }


TECH_STACK_KEYS = ["frontend", "backend", "database", "authentication", "hosting", "other"]


def validate_tech_stack(tech_stack: str, domain: str) -> dict:
    text = _as_text(tech_stack)
    try:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return {"score": 0, "missing": TECH_STACK_KEYS[:], "feedback": "No valid JSON found in output"}
        data = json.loads(match.group())
        if not isinstance(data, dict):
            return {"score": 0, "missing": TECH_STACK_KEYS[:], "feedback": "JSON is not an object"}
        missing = [k for k in TECH_STACK_KEYS if k not in data or not data[k]]
        score = max(0, 4 - len(missing))
        feedback = f"Missing keys: {', '.join(missing)}" if missing else "All required keys present"
        return {"score": score, "missing": missing, "feedback": feedback}
    except Exception as e:
        return {"score": 0, "missing": TECH_STACK_KEYS[:], "feedback": f"JSON parse error: {str(e)}"}


VALIDATORS = {
    "er_diagram": validate_er_diagram,
    "class_diagram": validate_class_diagram,
    "sequence_diagram": validate_sequence_diagram,
    "usecase_diagram": validate_usecase_diagram,
    "db_schema": validate_db_schema,
    "tech_stack": validate_tech_stack,
}


def validate_output(kind: str, output, domain: str) -> dict:
    return VALIDATORS[kind](output, domain)


# ─── Auto-fix prompt ─────────────────────────────────────────────────────────
FORMAT_HINTS = {
    "ER Diagram": "Return only the complete PlantUML code, starting with @startuml and ending with @enduml.",
    "Class Diagram": ("Give every class attributes with types and methods with parameters and return types. "
                      "Return only the complete PlantUML code, starting with @startuml and ending with @enduml."),
    "Sequence Diagram": "Return only the complete PlantUML code, starting with @startuml and ending with @enduml.",
    "Use Case Diagram": "Return only the complete PlantUML code, starting with @startuml and ending with @enduml.",
    "DB Schema": "Return only SQL CREATE TABLE statements with primary keys and foreign keys.",
    "Tech Stack": "Return only a JSON object with keys: frontend, backend, database, authentication, hosting, other.",
}


def auto_fix_prompt(description: str, output_type: str, previous_output: str,
                    validation: dict, domain: str, attempt: int = 1,
                    user_instructions: str = ""):
    missing_items = (
        list(validation.get("missing", []))
        + list(validation.get("missing_actors", []))
        + list(validation.get("missing_cases", []))
    )
    missing_items = list(dict.fromkeys(missing_items))  # de-duplicate, keep order
    if not missing_items:
        return None
    missing_str = ", ".join(missing_items)
    system_name = "software" if domain == "generic" else domain.replace("_", " ")
    fmt = FORMAT_HINTS.get(output_type, "Return only the requested output, no explanation.")

    prompt = f"""The previous {output_type} for a {system_name} system was incomplete.
It was missing: {missing_str}

Previous output:
{previous_output}

Please regenerate the complete {output_type} for this description:
{description}

Make sure to include ALL of these missing elements: {missing_str}
{fmt} No explanation."""

    if attempt >= 2:
        prompt += (
            f"\n\nIMPORTANT: a previous fix attempt STILL missed these. "
            f"Use these exact names verbatim in your output: {missing_str}"
        )
    if user_instructions:
        prompt += (
            "\n\nThe user previously asked for these changes; keep them applied in your output:\n"
            f"{user_instructions}"
        )
    return prompt
