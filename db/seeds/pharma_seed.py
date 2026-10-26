"""Rich pharmaceutical seed data for the platform.

This is intentionally detailed so the RAG layer has real content to retrieve
and the demo answers are grounded. All data is illustrative, not clinical
guidance.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# DRUGS — formulation, indications, interactions, special-population notes
# ---------------------------------------------------------------------------
DRUGS: list[dict] = [
    {
        "id": "DRG-0001",
        "name": "Metformin",
        "drug_class": "Biguanide (antihyperglycemic)",
        "therapeutic_area": "Endocrinology / Type 2 Diabetes",
        "formulation": "500 mg / 850 mg / 1000 mg film-coated tablets; 500 mg/5 mL oral solution",
        "indications": "First-line treatment of type 2 diabetes mellitus, alone or with other agents.",
        "mechanism": "Decreases hepatic glucose production, decreases intestinal glucose absorption, "
                     "and improves insulin sensitivity by increasing peripheral glucose uptake.",
        "renal_notes": "Contraindicated when eGFR < 30 mL/min/1.73m2. For eGFR 30-45, do not initiate; "
                       "if already taking, assess benefit/risk and consider dose reduction. Risk of lactic acidosis.",
        "hepatic_notes": "Avoid in hepatic impairment due to increased lactic acidosis risk.",
        "common_interactions": [
            "Iodinated contrast media — withhold at time of/ before imaging; risk of acute kidney injury.",
            "Alcohol — potentiates effect on lactate metabolism; avoid excessive intake.",
            "Carbonic anhydrase inhibitors (e.g., topiramate) — increase lactic acidosis risk.",
        ],
        "pregnancy": "Category B-equivalent; often continued/initiated in gestational diabetes per local guidance.",
        "storage": "Store below 30 C in original packaging; protect from moisture.",
        "regulatory_status": "Approved — CDSCO, US FDA, EMA.",
    },
    {
        "id": "DRG-0002",
        "name": "Atorvastatin",
        "drug_class": "HMG-CoA reductase inhibitor (statin)",
        "therapeutic_area": "Cardiology / Dyslipidemia",
        "formulation": "10 mg / 20 mg / 40 mg / 80 mg film-coated tablets",
        "indications": "Reduction of LDL-C; primary and secondary prevention of cardiovascular events.",
        "mechanism": "Competitively inhibits HMG-CoA reductase, the rate-limiting enzyme in cholesterol "
                     "biosynthesis, upregulating hepatic LDL receptors.",
        "renal_notes": "No dose adjustment required for renal impairment.",
        "hepatic_notes": "Contraindicated in active liver disease or unexplained persistent transaminase elevation.",
        "common_interactions": [
            "Strong CYP3A4 inhibitors (clarithromycin, itraconazole, HIV protease inhibitors) — raise statin "
            "levels and myopathy/rhabdomyolysis risk; limit dose.",
            "Grapefruit juice (large quantities) — increases exposure.",
            "Gemfibrozil — increased risk of myopathy; avoid combination.",
        ],
        "pregnancy": "Contraindicated in pregnancy and breastfeeding.",
        "storage": "Store below 25 C; protect from light.",
        "regulatory_status": "Approved — CDSCO, US FDA, EMA.",
    },
    {
        "id": "DRG-0003",
        "name": "Amoxicillin",
        "drug_class": "Aminopenicillin (beta-lactam antibiotic)",
        "therapeutic_area": "Infectious Disease",
        "formulation": "250 mg / 500 mg capsules; 125 mg/5 mL & 250 mg/5 mL powder for oral suspension",
        "indications": "Susceptible infections of respiratory tract, ENT, urinary tract, skin; H. pylori regimens.",
        "mechanism": "Inhibits bacterial cell-wall synthesis by binding penicillin-binding proteins.",
        "renal_notes": "Reduce dose/extend interval in severe renal impairment (CrCl < 30 mL/min).",
        "hepatic_notes": "Use with caution; monitor hepatic function in prolonged therapy.",
        "common_interactions": [
            "Methotrexate — amoxicillin may reduce renal clearance, increasing toxicity.",
            "Oral anticoagulants — possible increased INR.",
            "Allopurinol — increased incidence of rash.",
        ],
        "pregnancy": "Generally considered safe; commonly used in pregnancy where indicated.",
        "storage": "Capsules below 25 C; reconstituted suspension refrigerated, discard after 14 days.",
        "regulatory_status": "Approved — CDSCO, US FDA, EMA.",
    },
    {
        "id": "DRG-0004",
        "name": "Omeprazole",
        "drug_class": "Proton pump inhibitor (PPI)",
        "therapeutic_area": "Gastroenterology",
        "formulation": "20 mg / 40 mg delayed-release capsules; 40 mg powder for IV infusion",
        "indications": "GERD, peptic ulcer disease, Zollinger-Ellison syndrome, H. pylori eradication (combination).",
        "mechanism": "Irreversibly inhibits the H+/K+ ATPase proton pump in gastric parietal cells.",
        "renal_notes": "No adjustment for renal impairment.",
        "hepatic_notes": "Consider dose reduction in severe hepatic impairment.",
        "common_interactions": [
            "Clopidogrel — omeprazole inhibits CYP2C19, reducing clopidogrel activation; prefer alternative PPI.",
            "Methotrexate (high dose) — delayed elimination.",
            "Drugs requiring gastric acidity (e.g., atazanavir, ketoconazole) — reduced absorption.",
        ],
        "pregnancy": "Used when clearly needed; generally considered low risk.",
        "storage": "Store below 25 C; protect from moisture.",
        "regulatory_status": "Approved — CDSCO, US FDA, EMA.",
    },
    {
        "id": "DRG-0005",
        "name": "Warfarin",
        "drug_class": "Vitamin K antagonist (anticoagulant)",
        "therapeutic_area": "Hematology / Thrombosis",
        "formulation": "1 mg / 2 mg / 3 mg / 5 mg tablets",
        "indications": "Prevention/treatment of venous thromboembolism; stroke prevention in atrial fibrillation.",
        "mechanism": "Inhibits vitamin K epoxide reductase, reducing synthesis of clotting factors II, VII, IX, X.",
        "renal_notes": "Monitor more closely in renal impairment; no fixed adjustment.",
        "hepatic_notes": "Enhanced effect in hepatic impairment; monitor INR closely.",
        "common_interactions": [
            "NSAIDs — increased bleeding risk.",
            "Amiodarone — potentiates warfarin; reduce dose and monitor INR.",
            "Many antibiotics (e.g., metronidazole, co-trimoxazole) — raise INR.",
            "Vitamin K-rich foods — reduce effect.",
        ],
        "pregnancy": "Contraindicated (teratogenic) except in specific high-risk mechanical-valve cases under specialist care.",
        "storage": "Store below 25 C; protect from light.",
        "regulatory_status": "Approved — CDSCO, US FDA, EMA. Narrow therapeutic index — INR monitoring required.",
    },
    {
        "id": "DRG-0006",
        "name": "Salbutamol (Albuterol)",
        "drug_class": "Short-acting beta-2 agonist (SABA)",
        "therapeutic_area": "Respiratory / Asthma & COPD",
        "formulation": "100 mcg/actuation inhaler; 2 mg/5 mL syrup; 5 mg/mL nebulizer solution",
        "indications": "Relief of bronchospasm in asthma and COPD; exercise-induced bronchospasm.",
        "mechanism": "Selective beta-2 adrenoceptor agonist causing bronchial smooth-muscle relaxation.",
        "renal_notes": "No specific adjustment; caution in severe impairment.",
        "hepatic_notes": "No specific adjustment.",
        "common_interactions": [
            "Non-selective beta-blockers — antagonize bronchodilation; avoid.",
            "Other sympathomimetics — additive cardiovascular effects.",
            "Diuretics / corticosteroids — additive hypokalemia risk.",
        ],
        "pregnancy": "Considered acceptable for asthma control in pregnancy.",
        "storage": "Inhaler below 30 C; do not puncture or incinerate canister.",
        "regulatory_status": "Approved — CDSCO, US FDA, EMA.",
    },
]

# Explicit pairwise interaction matrix (for the interaction-check tool/agent)
DRUG_INTERACTIONS: list[dict] = [
    {
        "drug_a": "Warfarin", "drug_b": "Amoxicillin", "severity": "Moderate",
        "effect": "Amoxicillin may increase the anticoagulant effect of warfarin, raising INR and bleeding risk.",
        "management": "Monitor INR more frequently during and after the antibiotic course; adjust warfarin dose as needed.",
    },
    {
        "drug_a": "Omeprazole", "drug_b": "Clopidogrel", "severity": "Major",
        "effect": "Omeprazole inhibits CYP2C19, reducing conversion of clopidogrel to its active form and its antiplatelet effect.",
        "management": "Prefer pantoprazole or an H2 blocker; avoid concomitant omeprazole where possible.",
    },
    {
        "drug_a": "Atorvastatin", "drug_b": "Clarithromycin", "severity": "Major",
        "effect": "Strong CYP3A4 inhibition raises atorvastatin exposure, increasing myopathy/rhabdomyolysis risk.",
        "management": "Suspend atorvastatin during the clarithromycin course or use an alternative antibiotic.",
    },
    {
        "drug_a": "Metformin", "drug_b": "Iodinated contrast", "severity": "Major",
        "effect": "Risk of contrast-induced acute kidney injury precipitating metformin-associated lactic acidosis.",
        "management": "Withhold metformin at the time of imaging; restart 48 h after, once renal function confirmed stable.",
    },
]

# ---------------------------------------------------------------------------
# SOPs — standard operating procedures (manufacturing / QA)
# ---------------------------------------------------------------------------
SOPS: list[dict] = [
    {
        "id": "SOP-QA-014",
        "title": "Handling of Manufacturing Deviations",
        "department": "Quality Assurance",
        "version": "4.2",
        "effective_date": "2026-01-15",
        "scope": "All GMP manufacturing deviations across solid-dose and liquid lines.",
        "summary": "Defines classification (minor/major/critical), immediate containment, investigation timelines, "
                   "root-cause analysis (RCA) methodology, CAPA linkage, and QA closure for deviations.",
        "key_steps": [
            "Record the deviation in the QMS within 1 business day of detection.",
            "Classify severity: Minor (no product-quality impact), Major (potential impact), Critical (confirmed impact / patient safety).",
            "Quarantine affected material and halt the batch where severity is Major or Critical.",
            "Complete RCA within 30 calendar days; extensions require QA head approval.",
            "Link corrective and preventive actions (CAPA); QA approves closure.",
        ],
        "regulatory_refs": ["GMP (Schedule M / WHO TRS)", "US FDA 21 CFR 211.192"],
    },
    {
        "id": "SOP-MFG-007",
        "title": "Cleaning Validation for Shared Equipment",
        "department": "Manufacturing",
        "version": "3.0",
        "effective_date": "2025-11-01",
        "scope": "Shared product-contact equipment on multi-product lines.",
        "summary": "Describes cleaning procedures, acceptance limits (MACO), swab and rinse sampling, and revalidation triggers "
                   "to prevent cross-contamination between products.",
        "key_steps": [
            "Perform cleaning per the equipment-specific cleaning record immediately after campaign end.",
            "Collect swab samples at defined worst-case locations; collect final-rinse samples.",
            "Assay residues against MACO acceptance limits based on the most potent prior product.",
            "Revalidate on product introduction, formulation change, or three consecutive failures.",
        ],
        "regulatory_refs": ["GMP cleaning validation guidance", "ICH Q7"],
    },
    {
        "id": "SOP-QC-022",
        "title": "Out-of-Specification (OOS) Result Investigation",
        "department": "Quality Control",
        "version": "2.5",
        "effective_date": "2026-03-10",
        "scope": "All OOS laboratory results for raw materials, in-process, and finished product.",
        "summary": "Two-phase OOS investigation: Phase I laboratory assessment (analyst error, instrument, method) and "
                   "Phase II full-scale investigation (manufacturing review, re-sampling, statistical evaluation).",
        "key_steps": [
            "Analyst and supervisor conduct Phase I review within 1 business day; retain original data.",
            "If no assignable lab cause, escalate to Phase II with QA and production.",
            "Hypothesis testing / retesting only under an approved protocol — no 'testing into compliance'.",
            "Reach a scientifically justified conclusion; document batch disposition.",
        ],
        "regulatory_refs": ["US FDA OOS Guidance 2006", "ICH Q10"],
    },
    {
        "id": "SOP-REG-003",
        "title": "Change Control for Registered Products",
        "department": "Regulatory Affairs",
        "version": "5.1",
        "effective_date": "2025-09-20",
        "scope": "Any change affecting a product's registered details (formulation, process, site, specification).",
        "summary": "Classifies changes by regulatory impact, defines pre-approval vs notification routes per market "
                   "(CDSCO, FDA, EMA), and governs implementation only after required approvals.",
        "key_steps": [
            "Raise a change request in the QMS with rationale and impact assessment.",
            "Classify regulatory impact per each affected market's variation framework.",
            "Obtain internal cross-functional and regulatory approval before filing.",
            "Implement only after required agency approval/notification is confirmed.",
        ],
        "regulatory_refs": ["ICH Q12", "CDSCO post-approval change guidance", "US FDA SUPAC"],
    },
]

# ---------------------------------------------------------------------------
# REGULATORY DOCUMENTS — guidance excerpts
# ---------------------------------------------------------------------------
REGULATORY_DOCS: list[dict] = [
    {
        "id": "REG-ICH-Q7",
        "title": "ICH Q7 — Good Manufacturing Practice for Active Pharmaceutical Ingredients",
        "jurisdiction": "ICH (global)",
        "topic": "API GMP",
        "summary": "Guidance on GMP for the manufacture of active pharmaceutical ingredients, covering quality management, "
                   "personnel, buildings, process equipment, documentation, materials management, production controls, "
                   "validation, and change control for APIs.",
        "key_points": [
            "A quality unit independent of production must approve/reject APIs and intermediates.",
            "Critical process parameters and quality attributes must be defined and controlled.",
            "Process validation should confirm the process reproducibly yields material meeting specifications.",
        ],
    },
    {
        "id": "REG-ICH-Q9",
        "title": "ICH Q9 — Quality Risk Management",
        "jurisdiction": "ICH (global)",
        "topic": "Risk management",
        "summary": "A systematic framework for the assessment, control, communication, and review of risks to drug quality "
                   "across the product lifecycle, using tools such as FMEA, HACCP, and risk ranking.",
        "key_points": [
            "Risk evaluation should be based on scientific knowledge and link to patient protection.",
            "The level of effort/formality should be proportionate to the level of risk.",
            "Risk management is iterative and should be reviewed as new information emerges.",
        ],
    },
    {
        "id": "REG-FDA-DATA-INTEGRITY",
        "title": "US FDA — Data Integrity and Compliance with Drug CGMP",
        "jurisdiction": "US FDA",
        "topic": "Data integrity",
        "summary": "Clarifies the role of data integrity in CGMP, applying ALCOA principles (Attributable, Legible, "
                   "Contemporaneous, Original, Accurate) to electronic and paper records.",
        "key_points": [
            "Data must be attributable, legible, contemporaneous, original, and accurate (ALCOA).",
            "Audit trails for GMP-relevant electronic records must be enabled and reviewed.",
            "Access controls must prevent unauthorized changes; shared logins are discouraged.",
        ],
    },
    {
        "id": "REG-CDSCO-SCHEDULE-M",
        "title": "CDSCO — Schedule M (Good Manufacturing Practices, India)",
        "jurisdiction": "CDSCO (India)",
        "topic": "GMP (India)",
        "summary": "India's GMP requirements for premises, plant and equipment, and quality control for the manufacture "
                   "of pharmaceutical products, recently harmonized toward WHO-GMP expectations.",
        "key_points": [
            "Defines minimum requirements for manufacturing premises and environmental controls.",
            "Requires a functioning quality control laboratory and documented procedures.",
            "Mandates self-inspection/quality audits and product recall procedures.",
        ],
    },
]

# ---------------------------------------------------------------------------
# BATCHES & DEVIATIONS — structured operational records
# ---------------------------------------------------------------------------
BATCHES: list[dict] = [
    {"id": "BATCH-2026-0417", "product": "Metformin 500 mg tablets", "plant": "Baddi Unit 2",
     "batch_size": "250,000 tablets", "status": "Released", "manufactured_on": "2026-02-11",
     "notes": "All in-process checks within limits; QC release complete."},
    {"id": "BATCH-2026-0418", "product": "Atorvastatin 20 mg tablets", "plant": "Baddi Unit 2",
     "batch_size": "180,000 tablets", "status": "Quarantine", "manufactured_on": "2026-02-14",
     "notes": "Dissolution result under investigation (see DEV-2026-0032)."},
    {"id": "BATCH-2026-0419", "product": "Amoxicillin 500 mg capsules", "plant": "Sikkim Unit 1",
     "batch_size": "320,000 capsules", "status": "Released", "manufactured_on": "2026-02-16",
     "notes": "Released; minor documentation deviation closed (DEV-2026-0031)."},
    {"id": "BATCH-2026-0420", "product": "Omeprazole 20 mg capsules", "plant": "Sikkim Unit 1",
     "batch_size": "210,000 capsules", "status": "Rejected", "manufactured_on": "2026-02-18",
     "notes": "Critical deviation — pellet coating failure (DEV-2026-0033); batch rejected."},
]

DEVIATIONS: list[dict] = [
    {
        "id": "DEV-2026-0031", "batch": "BATCH-2026-0419", "severity": "Minor",
        "title": "Missing initials on in-process check log",
        "description": "An in-process weight-variation check at 10:40 was recorded but the operator failed to initial "
                       "the entry. No impact on product quality; data verified against the automated balance log.",
        "root_cause": "Human oversight during shift handover.",
        "capa": "Retraining on GDP (good documentation practice); added a shift-handover checklist line item.",
        "status": "Closed", "classification_ref": "SOP-QA-014",
    },
    {
        "id": "DEV-2026-0032", "batch": "BATCH-2026-0418", "severity": "Major",
        "title": "Dissolution result near lower specification limit",
        "description": "Stage-1 dissolution for Atorvastatin 20 mg returned 78% at 30 min against an NLT 80% limit for "
                       "two of six units. Batch quarantined pending OOS investigation.",
        "root_cause": "Under investigation — possible compression-force variability on the tablet press.",
        "capa": "Phase II OOS investigation open per SOP-QC-022; compression parameters under review.",
        "status": "Open", "classification_ref": "SOP-QC-022",
    },
    {
        "id": "DEV-2026-0033", "batch": "BATCH-2026-0420", "severity": "Critical",
        "title": "Enteric coating failure on omeprazole pellets",
        "description": "Acid-resistance test failed: >10% drug release in the acid stage versus NMT 10% requirement, "
                       "indicating compromised enteric protection. Confirmed product-quality impact.",
        "root_cause": "Coating pan inlet-air temperature excursion caused uneven film formation.",
        "capa": "Batch rejected; coating process re-validated; temperature alarm limits tightened; see change control SOP-REG-003.",
        "status": "Closed", "classification_ref": "SOP-QA-014",
    },
]


def all_documents() -> list[dict]:
    """Flatten every seed record into retrievable documents with text + metadata.

    Each returned item: {"id", "collection", "text", "metadata"}.
    `text` is what gets embedded; `metadata` is stored alongside for filtering.
    """
    docs: list[dict] = []

    for d in DRUGS:
        text = (
            f"{d['name']} ({d['drug_class']}). Therapeutic area: {d['therapeutic_area']}. "
            f"Formulation: {d['formulation']}. Indications: {d['indications']} "
            f"Mechanism: {d['mechanism']} Renal: {d['renal_notes']} Hepatic: {d['hepatic_notes']} "
            f"Pregnancy: {d['pregnancy']} Storage: {d['storage']} "
            f"Interactions: {' '.join(d['common_interactions'])} Status: {d['regulatory_status']}"
        )
        docs.append({"id": d["id"], "collection": "drug_formulations", "text": text,
                     "metadata": {"name": d["name"], "therapeutic_area": d["therapeutic_area"],
                                  "drug_class": d["drug_class"]}})

    for s in SOPS:
        text = (
            f"SOP {s['id']} v{s['version']}: {s['title']} ({s['department']}). "
            f"Scope: {s['scope']} Summary: {s['summary']} "
            f"Key steps: {' '.join(s['key_steps'])} "
            f"Regulatory references: {', '.join(s['regulatory_refs'])}."
        )
        docs.append({"id": s["id"], "collection": "sops", "text": text,
                     "metadata": {"title": s["title"], "department": s["department"],
                                  "version": s["version"]}})

    for r in REGULATORY_DOCS:
        text = (
            f"{r['id']}: {r['title']} [{r['jurisdiction']}] — topic: {r['topic']}. "
            f"Summary: {r['summary']} Key points: {' '.join(r['key_points'])}"
        )
        docs.append({"id": r["id"], "collection": "regulatory_docs", "text": text,
                     "metadata": {"title": r["title"], "jurisdiction": r["jurisdiction"],
                                  "topic": r["topic"]}})

    for b in BATCHES:
        text = (f"Batch {b['id']}: {b['product']} at {b['plant']}, size {b['batch_size']}, "
                f"status {b['status']}, manufactured {b['manufactured_on']}. Notes: {b['notes']}")
        docs.append({"id": b["id"], "collection": "enterprise_knowledge", "text": text,
                     "metadata": {"product": b["product"], "plant": b["plant"], "status": b["status"]}})

    for v in DEVIATIONS:
        text = (f"Deviation {v['id']} ({v['severity']}) on {v['batch']}: {v['title']}. "
                f"{v['description']} Root cause: {v['root_cause']} CAPA: {v['capa']} "
                f"Status: {v['status']} (ref {v['classification_ref']}).")
        docs.append({"id": v["id"], "collection": "enterprise_knowledge", "text": text,
                     "metadata": {"severity": v["severity"], "batch": v["batch"], "status": v["status"]}})

    return docs
