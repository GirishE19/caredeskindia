"""Idempotent seed script for Bengaluru procedure costs and partner hospitals."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PartnerHospital, ProcedureCost

SEED_PROCEDURES: list[dict] = [
    # Orthopedics
    {
        "specialty": "Orthopedics",
        "procedure_name": "Total Knee Replacement (Unilateral)",
        "bengaluru_cost_min_usd": 4200,
        "bengaluru_cost_max_usd": 6500,
        "us_cost_usd": 38000,
        "uk_cost_usd": 19500,
        "uae_cost_usd": 16000,
        "hospital_stay_days": "4–5 days",
        "inclusions_note": (
            "Typically includes standard private room, surgeon & anesthesia fees, standard imported implant, "
            "and in-hospital physiotherapy. Excludes flights, hotel recovery, and custom/robotic upgrades."
        ),
        "display_order": 1,
    },
    {
        "specialty": "Orthopedics",
        "procedure_name": "Total Hip Replacement",
        "bengaluru_cost_min_usd": 4800,
        "bengaluru_cost_max_usd": 7400,
        "us_cost_usd": 40000,
        "uk_cost_usd": 20500,
        "uae_cost_usd": 17500,
        "hospital_stay_days": "4–6 days",
        "inclusions_note": (
            "Includes surgeon & OT charges, standard ceramic/titanium implant, routine lab tests, and inpatient rehab. "
            "Excludes extended ICU stay, pre-existing condition workups, and post-discharge accommodation."
        ),
        "display_order": 2,
    },
    {
        "specialty": "Orthopedics",
        "procedure_name": "ACL Reconstruction (Arthroscopic)",
        "bengaluru_cost_min_usd": 2400,
        "bengaluru_cost_max_usd": 3800,
        "us_cost_usd": 22000,
        "uk_cost_usd": 10500,
        "uae_cost_usd": 9200,
        "hospital_stay_days": "1–2 days",
        "inclusions_note": (
            "Covers arthroscopy, graft fixation, anesthesia, and initial knee brace. "
            "Excludes multi-week outpatient physiotherapy and meniscus repair add-ons if required intra-op."
        ),
        "display_order": 3,
    },
    {
        "specialty": "Orthopedics",
        "procedure_name": "Spinal Fusion (Single Level)",
        "bengaluru_cost_min_usd": 5800,
        "bengaluru_cost_max_usd": 8900,
        "us_cost_usd": 65000,
        "uk_cost_usd": 29000,
        "uae_cost_usd": 24000,
        "hospital_stay_days": "5–7 days",
        "inclusions_note": (
            "Includes neuro/spine surgeon team, standard titanium pedicle screws/cage, inpatient ward, and nursing care. "
            "Excludes neuromonitoring surcharge, bone graft substitutes, and flights."
        ),
        "display_order": 4,
    },
    # Dental
    {
        "specialty": "Dental",
        "procedure_name": "Single Dental Implant (Titanium + Crown)",
        "bengaluru_cost_min_usd": 650,
        "bengaluru_cost_max_usd": 1100,
        "us_cost_usd": 4200,
        "uk_cost_usd": 3100,
        "uae_cost_usd": 2400,
        "hospital_stay_days": "Outpatient (2 visits)",
        "inclusions_note": (
            "Includes implant fixture, abutment, zirconia crown, and CBCT scan. "
            "Excludes bone grafting or sinus lift if insufficient bone volume is present."
        ),
        "display_order": 10,
    },
    {
        "specialty": "Dental",
        "procedure_name": "All-on-4 Full Arch Implants (Per Arch)",
        "bengaluru_cost_min_usd": 4500,
        "bengaluru_cost_max_usd": 7200,
        "us_cost_usd": 26000,
        "uk_cost_usd": 18000,
        "uae_cost_usd": 13500,
        "hospital_stay_days": "Outpatient (5–7 days)",
        "inclusions_note": (
            "Includes 4 Swiss/European-grade implants, temporary fixed bridge, and final prosthetic arch plan. "
            "Excludes general anesthesia sedation fees, extractions, and second travel visit for final bridge if staged."
        ),
        "display_order": 11,
    },
    {
        "specialty": "Dental",
        "procedure_name": "Porcelain Veneers (Smile Arch – 8 Teeth)",
        "bengaluru_cost_min_usd": 1900,
        "bengaluru_cost_max_usd": 3200,
        "us_cost_usd": 12800,
        "uk_cost_usd": 9200,
        "uae_cost_usd": 6800,
        "hospital_stay_days": "Outpatient (4–6 days)",
        "inclusions_note": (
            "Includes digital smile design mock-up, E-max porcelain veneers, and bonding appointments. "
            "Excludes pre-treatment gum contouring, whitening, or root canal therapy."
        ),
        "display_order": 12,
    },
    # IVF
    {
        "specialty": "IVF",
        "procedure_name": "Standard IVF Cycle (Self-Egg)",
        "bengaluru_cost_min_usd": 2600,
        "bengaluru_cost_max_usd": 3900,
        "us_cost_usd": 18500,
        "uk_cost_usd": 10500,
        "uae_cost_usd": 8500,
        "hospital_stay_days": "Outpatient (18–21 days)",
        "inclusions_note": (
            "Includes fertility consultations, ultrasound monitoring, egg retrieval, embryology lab, and fresh transfer. "
            "Excludes stimulation medications (approx. $600–$1,200), PGT-A testing, and cryo-storage renewal."
        ),
        "display_order": 20,
    },
    {
        "specialty": "IVF",
        "procedure_name": "IVF with ICSI & Frozen Embryo Transfer",
        "bengaluru_cost_min_usd": 3300,
        "bengaluru_cost_max_usd": 4800,
        "us_cost_usd": 22500,
        "uk_cost_usd": 12800,
        "uae_cost_usd": 10200,
        "hospital_stay_days": "Outpatient (2 visits / 3 wks)",
        "inclusions_note": (
            "Includes ICSI fertilization, blastocyst culture, vitrification (first 6 months), and one frozen transfer cycle. "
            "Excludes hormonal drugs, genetic screening (PGT), and donor services."
        ),
        "display_order": 21,
    },
    {
        "specialty": "IVF",
        "procedure_name": "Egg Freezing (Oocyte Cryopreservation)",
        "bengaluru_cost_min_usd": 1800,
        "bengaluru_cost_max_usd": 2900,
        "us_cost_usd": 12000,
        "uk_cost_usd": 6800,
        "uae_cost_usd": 5600,
        "hospital_stay_days": "Outpatient (14–16 days)",
        "inclusions_note": (
            "Includes baseline hormone panel, monitoring scans, oocyte retrieval under sedation, and first-year storage. "
            "Excludes injectable medications and annual storage renewals after year one."
        ),
        "display_order": 22,
    },
    # Cardiac
    {
        "specialty": "Cardiac",
        "procedure_name": "Coronary Artery Bypass Graft (CABG)",
        "bengaluru_cost_min_usd": 5500,
        "bengaluru_cost_max_usd": 8500,
        "us_cost_usd": 92000,
        "uk_cost_usd": 38000,
        "uae_cost_usd": 29000,
        "hospital_stay_days": "7–10 days",
        "inclusions_note": (
            "Includes cardiothoracic surgical team, standard ICU (2–3 days) & ward stay, routine bloodwork, and post-op echo. "
            "Excludes pre-op angiogram, blood products above package limit, and prolonged ICU ventilation."
        ),
        "display_order": 30,
    },
    {
        "specialty": "Cardiac",
        "procedure_name": "Single Heart Valve Replacement",
        "bengaluru_cost_min_usd": 6800,
        "bengaluru_cost_max_usd": 10500,
        "us_cost_usd": 105000,
        "uk_cost_usd": 42000,
        "uae_cost_usd": 34000,
        "hospital_stay_days": "8–10 days",
        "inclusions_note": (
            "Includes surgical package, ICU & private room recovery, and standard mechanical/bioprosthetic valve estimate. "
            "Excludes specialized transcatheter (TAVI) devices, complex redo surgery, and travel costs."
        ),
        "display_order": 31,
    },
    {
        "specialty": "Cardiac",
        "procedure_name": "Coronary Angioplasty (with 1 DES Stent)",
        "bengaluru_cost_min_usd": 3200,
        "bengaluru_cost_max_usd": 4900,
        "us_cost_usd": 31000,
        "uk_cost_usd": 16500,
        "uae_cost_usd": 12800,
        "hospital_stay_days": "2–3 days",
        "inclusions_note": (
            "Includes cath lab procedure, one FDA-approved drug-eluting stent, cardiologist fee, and observation ward. "
            "Excludes additional stents if multi-vessel blockage is discovered and IVUS/FFR diagnostics."
        ),
        "display_order": 32,
    },
    # Ayurveda
    {
        "specialty": "Ayurveda",
        "procedure_name": "Traditional Panchakarma Detox (14 Days)",
        "bengaluru_cost_min_usd": 1400,
        "bengaluru_cost_max_usd": 2400,
        "us_cost_usd": 6500,
        "uk_cost_usd": 4900,
        "uae_cost_usd": 4200,
        "hospital_stay_days": "14 days (residential)",
        "inclusions_note": (
            "Includes BAMS doctor consultations, daily therapist sessions, classical herbal oils, dosha-balanced meals, "
            "and private room stay. Excludes flights, take-home formulations, and specialist labs."
        ),
        "display_order": 40,
    },
    {
        "specialty": "Ayurveda",
        "procedure_name": "Stress & Sleep Rejuvenation (10 Days)",
        "bengaluru_cost_min_usd": 950,
        "bengaluru_cost_max_usd": 1650,
        "us_cost_usd": 4800,
        "uk_cost_usd": 3600,
        "uae_cost_usd": 3100,
        "hospital_stay_days": "10 days (residential)",
        "inclusions_note": (
            "Includes Shirodhara/Abhyanga therapies, guided pranayama & yoga, vegetarian sattvic dining, and physician check-ins. "
            "Excludes airport transfers, companion room upgrades, and external medical tests."
        ),
        "display_order": 41,
    },
    {
        "specialty": "Ayurveda",
        "procedure_name": "Joint & Spine Ayurveda Care (21 Days)",
        "bengaluru_cost_min_usd": 1950,
        "bengaluru_cost_max_usd": 3200,
        "us_cost_usd": 9200,
        "uk_cost_usd": 6800,
        "uae_cost_usd": 5900,
        "hospital_stay_days": "21 days (residential)",
        "inclusions_note": (
            "Includes Kati Basti/Pizhichil regimens, daily clinical review, therapeutic diet, and gentle mobility sessions. "
            "Excludes MRI/X-ray imaging, companion meals, and post-program herbal refills."
        ),
        "display_order": 42,
    },
]

SEED_HOSPITALS: list[dict] = [
    {
        "name": "Narayana Health City",
        "area": "Bommasandra, Bengaluru",
        "accreditations": "NABH, JCI",
        "bed_capacity": "1,000+ beds",
        "specialties": "Cardiac Sciences, Orthopedics, Oncology, Neurosciences, Organ Transplant",
        "international_desk": True,
        "tagline": "Flagship quaternary-care campus renowned globally for high-volume cardiac and surgical excellence.",
        "summary": (
            "A leading multi-specialty health city in southern Bengaluru with dedicated international patient "
            "coordinators, Visa Invitation Letter support, interpreter services, and transparent bundled estimates."
        ),
        "display_order": 1,
    },
    {
        "name": "Manipal Hospital",
        "area": "Old Airport Road, Bengaluru",
        "accreditations": "NABH, JCI",
        "bed_capacity": "600+ beds",
        "specialties": "Orthopedics, Cardiac Care, IVF & Fertility, Neurology, Gastroenterology",
        "international_desk": True,
        "tagline": "Trusted central Bengaluru tertiary hospital combining robotic surgery with seamless patient hospitality.",
        "summary": (
            "Centrally located for shorter recovery commutes from hotels and serviced apartments, offering "
            "streamlined second-opinion teleconsults and multilingual assistance for visiting families."
        ),
        "display_order": 2,
    },
    {
        "name": "Aster CMI Hospital",
        "area": "Hebbal, Bengaluru",
        "accreditations": "NABH, JCI",
        "bed_capacity": "500+ beds",
        "specialties": "Cardiac Sciences, Robotic Orthopedics, Liver & GI, Urology, Spine Care",
        "international_desk": True,
        "tagline": "Modern North Bengaluru center conveniently positioned along the Kempegowda Airport corridor.",
        "summary": (
            "Designed for minimal airport transfer times and patient comfort, with advanced modular OTs, "
            "dedicated international lounges, and structured discharge summaries for home-country physicians."
        ),
        "display_order": 3,
    },
    {
        "name": "Apollo Hospitals",
        "area": "Bannerghatta Road, Bengaluru",
        "accreditations": "NABH, JCI",
        "bed_capacity": "250+ beds",
        "specialties": "Orthopedics, Cardiac Care, Minimally Invasive Surgery, Bariatrics, Dental & Maxillofacial",
        "international_desk": True,
        "tagline": "Internationally recognized specialist hospital focusing on minimally invasive procedures and rapid recovery.",
        "summary": (
            "Part of one of Asia's most established hospital networks, providing fast written treatment estimates, "
            "transparent direct-to-hospital billing, and continuity-of-care video follow-ups after you fly home."
        ),
        "display_order": 4,
    },
]


def seed_database(db: Session) -> None:
    """Insert sample Bengaluru procedure costs and partner hospitals if absent."""
    inserted = False

    existing_procedures = {
        (row.specialty, row.procedure_name)
        for row in db.execute(
            select(ProcedureCost.specialty, ProcedureCost.procedure_name)
        ).all()
    }
    for item in SEED_PROCEDURES:
        key = (item["specialty"], item["procedure_name"])
        if key not in existing_procedures:
            db.add(ProcedureCost(**item))
            inserted = True

    existing_hospitals = set(db.scalars(select(PartnerHospital.name)).all())
    for item in SEED_HOSPITALS:
        if item["name"] not in existing_hospitals:
            db.add(PartnerHospital(**item))
            inserted = True

    if inserted:
        db.commit()
