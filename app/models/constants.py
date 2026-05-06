"""Static constants, presets, and curated mining learning content."""

from __future__ import annotations

from app.config import APP_VERSION

APP_BADGES = [
    "Rising Miner",
    "Safety Champion",
    "Ventilation Ace",
    "Numerical Ninja",
    "Top Performer",
]

USER_ROLES = [
    "student",
    "faculty",
    "admin",
    "guest",
]

VISIBLE_ROLES = {
    "Student": "student",
    "Faculty": "faculty",
    "Admin": "admin",
}

SUBJECTS = [
    "Mining Engineering",
    "Mine Safety",
    "Mine Legislation",
    "Rock Mechanics",
    "Mine Ventilation",
    "Mineral Processing",
    "Geology",
    "Surveying",
    "Environmental Engineering",
    "Mathematics",
    "Physics",
    "Chemistry",
]

MINING_TOPICS = [
    "Mine Ventilation",
    "Drilling and Blasting",
    "Strata Control",
    "Mine Surveying",
    "Mine Machinery",
    "Underground Mining",
    "Opencast Mining",
    "Mine Legislation",
    "Mine Safety",
    "DGMS Rules",
    "Mine Rescue",
    "Geology",
    "Mineral Processing",
    "Rock Mechanics",
    "Environmental Engineering",
    "Coal Mining",
    "Metal Mining",
    "Slope Stability",
]

QUIZ_TYPES = [
    "Full Mock Test",
    "Topic-wise Test",
    "Chapter-wise Test",
    "Daily Practice",
    "Custom Test",
    "Previous-year Pattern",
    "Weak Topic Booster",
    "Mistake Retry",
    "Faculty Assignment",
]

QUESTION_DIFFICULTIES = [
    "easy",
    "medium",
    "hard",
]

QUESTION_STATUSES = [
    "pending",
    "approved",
    "rejected",
]

QUESTION_TYPES = [
    "mcq",
    "numerical",
    "case_study",
]

CORRECT_OPTIONS = [
    "A",
    "B",
    "C",
    "D",
]

SECURITY_QUESTIONS = [
    "What is your favorite mining subject?",
    "What was the name of your first school?",
    "What is your mother’s first name?",
    "What is your favorite instructor nickname?",
    "What city were you born in?",
]

DEFAULT_BATCH_TYPES = [
    "Class",
    "College Batch",
    "Department",
]

ASSIGNMENT_STATUSES = [
    "draft",
    "active",
    "closed",
]

REVISION_STAGES = [
    1,
    3,
    7,
    15,
    30,
]

SOFTWARE_VERSION_LABEL = f"v{APP_VERSION}"

GREETING_LINES = [
    "Welcome back to your mining prep cockpit.",
    "Every focused quiz moves your rank upward.",
    "Strong revision today builds safer engineering tomorrow.",
]

MOTIVATIONAL_LINES = [
    "Small daily consistency beats last-minute panic.",
    "Safety concepts remembered today save marks tomorrow.",
    "Reviewing your weak topics is the fastest rank booster.",
    "One solid retry session can change your leaderboard position.",
]

STATUS_COLORS = {
    "approved": "#22C55E",
    "pending": "#F59E0B",
    "rejected": "#EF4444",
    "active": "#22C55E",
    "closed": "#94A3B8",
    "draft": "#38BDF8",
}

ROLE_COLORS = {
    "student": "#2563EB",
    "faculty": "#7C3AED",
    "admin": "#10B981",
    "guest": "#64748B",
}

MINING_KNOWLEDGE_BASE = {
    "Mine Ventilation": {
        "title": "Ventilation Fundamentals",
        "theory": "Mine ventilation controls air quality, temperature, and gas concentration in underground workings.",
        "formulas": ["Q = A x V", "P = R x Q^2"],
        "definitions": ["Q: air quantity", "A: airway area", "V: air velocity"],
        "shortcuts": ["Track airflow with intake-return mapping.", "Use leakage checks before fan calculations."],
        "common_mistakes": ["Confusing air quantity with pressure.", "Ignoring airway resistance in fan questions."],
        "law_reference": "DGMS ventilation standards and statutory airflow requirements.",
    },
    "Mine Safety": {
        "title": "Safety and Hazard Control",
        "theory": "Mine safety depends on hazard identification, gas monitoring, PPE use, safe blasting, and statutory compliance.",
        "formulas": ["Risk = Probability x Severity"],
        "definitions": ["Permissible limit: regulatory exposure threshold", "PPE: personal protective equipment"],
        "shortcuts": ["Gas test before blasting.", "Check roof support before entry."],
        "common_mistakes": ["Skipping pre-shift inspection sequence.", "Ignoring ventilation before electrical work."],
        "law_reference": "DGMS circulars, Mines Act, and rescue regulations.",
    },
    "Mine Legislation": {
        "title": "Mining Law and Compliance",
        "theory": "Mining law questions usually test statutory responsibility, reporting, working hours, safety obligations, and inspection powers.",
        "formulas": [],
        "definitions": ["DGMS: Directorate General of Mines Safety", "Mines Act: core statutory mining law"],
        "shortcuts": ["Remember inspector powers separately from manager duties."],
        "common_mistakes": ["Mixing Mines Act provisions with Metalliferous Regulations."],
        "law_reference": "Mines Act 1952, Coal Mines Regulations, Metalliferous Mines Regulations.",
    },
    "Drilling and Blasting": {
        "title": "Blasting Control",
        "theory": "Blasting efficiency depends on burden, spacing, stemming, charge concentration, and blast sequencing.",
        "formulas": ["Powder Factor = Tonnage / Explosive Quantity"],
        "definitions": ["Burden: distance to nearest free face", "Stemming: inert material over explosive column"],
        "shortcuts": ["Check charge per delay and blast hole condition first."],
        "common_mistakes": ["Using inconsistent explosive units.", "Ignoring stemming length in calculations."],
        "law_reference": "Explosives Rules and DGMS blasting safety provisions.",
    },
    "Rock Mechanics": {
        "title": "Rock Mechanics Essentials",
        "theory": "Rock strength, deformation, and discontinuity behavior drive ground control and support decisions.",
        "formulas": ["Stress = Force / Area", "Safety Factor = Resisting Force / Driving Force"],
        "definitions": ["UCS: uniaxial compressive strength", "Joint set: repeated plane of weakness"],
        "shortcuts": ["Relate failure mode to field condition.", "Remember stress concentration near openings."],
        "common_mistakes": ["Confusing tensile and compressive failure criteria."],
        "law_reference": "Support design should align with statutory safety practice.",
    },
}

CALCULATOR_DEFINITIONS = {
    "air_quantity": {
        "title": "Air Quantity",
        "formula": "Q = A x V",
        "fields": ["Area (m^2)", "Velocity (m/s)"],
        "unit": "m^3/s",
    },
    "fan_pressure": {
        "title": "Fan Pressure",
        "formula": "P = R x Q^2",
        "fields": ["Resistance", "Quantity (m^3/s)"],
        "unit": "Pa",
    },
    "blasting_charge": {
        "title": "Blasting Charge",
        "formula": "Charge = Hole Length x Charge Concentration",
        "fields": ["Hole Length (m)", "Charge Concentration (kg/m)"],
        "unit": "kg",
    },
    "powder_factor": {
        "title": "Powder Factor",
        "formula": "Powder Factor = Tonnage / Explosive Quantity",
        "fields": ["Tonnage (t)", "Explosive Quantity (kg)"],
        "unit": "t/kg",
    },
    "tonnage": {
        "title": "Tonnage",
        "formula": "Tonnage = Volume x Density",
        "fields": ["Volume (m^3)", "Density (t/m^3)"],
        "unit": "t",
    },
    "slope_angle": {
        "title": "Slope Angle",
        "formula": "Angle = arctan(Vertical / Horizontal)",
        "fields": ["Vertical Height", "Horizontal Distance"],
        "unit": "deg",
    },
}

CASE_STUDY_PROMPTS = [
    "A panel shows rising methane concentration during a delay sequence. What should the deputy do first?",
    "A haul road is failing after rain. Which slope-stability indicators require immediate escalation?",
    "A fan trip causes a return airway stagnation event. What is the safest operational response?",
]
