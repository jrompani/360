"""
Script para inicializar la base de datos con datos de ejemplo.
Ejecutar con: python init_db.py
"""

from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from config import DATABASE_URL
from database import Base
from models import Survey, CompetencyBankVersion, Competency
from services import SurveyService, CompetencyService

engine = create_engine(DATABASE_URL)
Base.metadata.create_all(bind=engine)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_database():
    db = SessionLocal()
    print("=" * 60)
    print("Inicializando base de datos")
    print("=" * 60)

    # Crear banco de competencias
    print("\n[1] Creando banco de competencias v1...")
    bank = CompetencyService.create_competency_bank(db)
    print(f"    ✓ Banco creado: {bank.competency_bank_version_id}")

    # Definir competencias según proyecto
    competencies_data = [
        ("Delivery", "core"),
        ("Level of Autonomy", "core"),
        ("Systemic Impact", "core"),
        ("Ability to Innovate", "core"),
        ("Maturity in Decision-Making", "core"),
        ("Customer Orientation", "core"),
        ("Ability to Work with Others", "collaboration"),
        ("Ability to Develop Others", "collaboration"),
        ("Willingness to Help Others", "collaboration"),
        ("Constructive Problem Solving", "collaboration"),
    ]

    print("\n[2] Agregando competencias...")
    for name, dimension in competencies_data:
        comp = CompetencyService.add_competency(db, bank.competency_bank_version_id, name, dimension)
        print(f"    ✓ {name} (dimensión: {dimension})")

    # Crear encuesta de ejemplo
    print("\n[3] Creando encuesta de ejemplo...")
    survey = SurveyService.create_survey(
        db,
        name="Evaluación 360° - Q3 2026 - EJEMPLO",
        open_at=datetime.utcnow(),
        close_at=datetime.utcnow() + timedelta(days=30)
    )
    print(f"    ✓ Encuesta creada: {survey.survey_id}")

    print("\n" + "=" * 60)
    print("✓ Base de datos inicializada correctamente")
    print("=" * 60)
    print(f"\nBanco de competencias: {bank.competency_bank_version_id}")
    print(f"Encuesta de ejemplo: {survey.survey_id}")

    db.close()


if __name__ == "__main__":
    init_database()
