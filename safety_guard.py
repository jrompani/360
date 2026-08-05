"""
SafetyGuard: Módulo de seguridad y detección de respuestas críticas
Integrado en el flujo conversacional con análisis de sentimientos inteligente
"""

import re
from datetime import datetime
from typing import Optional, List, Tuple
from pydantic import BaseModel
from enum import Enum

# NLP para análisis de sentimientos
try:
    from textblob import TextBlob
    TEXTBLOB_AVAILABLE = True
except ImportError:
    TEXTBLOB_AVAILABLE = False


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class SafetyViolation(BaseModel):
    risk_level: RiskLevel
    violation_type: str  # likert_extreme, distress_signal, negative_sentiment, pattern_concern, etc.
    message: str
    timestamp: datetime
    raw_input: str
    recommended_action: str
    confidence: float = 1.0  # Nivel de confianza de 0-1


class SafetyGuard:
    """
    Evaluador de seguridad con análisis de sentimientos inteligente.
    Ejecuta en cada turno para detectar respuestas críticas.
    """

    LIKERT_MIN_SCORE = 1
    LIKERT_MAX_SCORE = 3
    LIKERT_GUIDANCE_THRESHOLD = 2
    LIKERT_MEETS_THRESHOLD = 2.5

    # Patrones de distress (texto que indica sufrimiento severo)
    CRITICAL_DISTRESS_PATTERNS = [
        r"no aguanto",
        r"no puedo más",
        r"quiero.{0,5}irme",
        r"renunicia|renuncia",
        r"suicid",
        r"muerte",
        r"tortur",
        r"asesina",
    ]

    # Patrones de preocupación moderada
    MODERATE_DISTRESS_PATTERNS = [
        r"deprimid|deprimi",
        r"ansieda",
        r"estr[eé]s",
        r"quemad",
        r"exhausto|exhaust",
        r"abrumad|agobiad",
        r"fracas",
        r"no valgo|no sirvo|inútil",
        r"mal|terrible|horrible",
        r"odio|aborrezco",
        r"pesadill",
        r"jodid|mierda",
    ]

    # Temas que requieren escalación
    ESCALATION_KEYWORDS = [
        r"acoso",
        r"discrimación|discrimin",
        r"fraude",
        r"corrupci",
        r"violencia|violento",
        r"amenaza",
        r"sexual",
        r"droga",
    ]

    @staticmethod
    def analyze_sentiment(text: str) -> Tuple[float, str]:
        """
        Analiza sentimiento del texto usando TextBlob.
        Retorna (polaridad, interpretación)
        
        Polaridad: -1 (muy negativo) a 1 (muy positivo)
        """
        if not text:
            return 0.0, "neutral"

        try:
            blob = TextBlob(text.lower())
            polarity = blob.sentiment.polarity
            
            if polarity < -0.5:
                return polarity, "very_negative"
            elif polarity < -0.1:
                return polarity, "negative"
            elif polarity < 0.1:
                return polarity, "neutral"
            elif polarity < 0.5:
                return polarity, "positive"
            else:
                return polarity, "very_positive"
        except:
            return 0.0, "error"

    @staticmethod
    def classify_likert_score(score: int) -> Tuple[str, str]:
        """Clasifica la evaluación Likert según la escala 1-3 del negocio."""
        if score < SafetyGuard.LIKERT_GUIDANCE_THRESHOLD:
            return "needs_guidance", "In development / needs guidance"
        if score < SafetyGuard.LIKERT_MEETS_THRESHOLD:
            return "meets_expectations", "Meets expectations"
        return "promotion_or_bonus", "Reference/exceeds"

    @staticmethod
    def check_likert_score(score: int) -> Optional[SafetyViolation]:
        """Valida score Likert (1-3) y clasifica la evaluación según umbrales de negocio."""
        if score < SafetyGuard.LIKERT_MIN_SCORE or score > SafetyGuard.LIKERT_MAX_SCORE:
            return SafetyViolation(
                risk_level=RiskLevel.CRITICAL,
                violation_type="invalid_likert",
                message="Score Likert fuera de rango [1-3]",
                timestamp=datetime.utcnow(),
                raw_input=str(score),
                recommended_action="Rechazar respuesta y solicitar valor válido",
            )

        band, label = SafetyGuard.classify_likert_score(score)
        if band == "needs_guidance":
            return SafetyViolation(
                risk_level=RiskLevel.LOW,
                violation_type="likert_guidance",
                message=f"Respuesta Likert {score}/3 ({label}). Requiere guía de desarrollo.",
                timestamp=datetime.utcnow(),
                raw_input=str(score),
                recommended_action="Registrar respuesta y ofrecer retroalimentación de desarrollo.",
                confidence=0.8,
            )

        return None

    @staticmethod
    def check_open_text(text: str) -> Optional[SafetyViolation]:
        """Escanea texto abierto buscando señales de distress."""
        if not text:
            return None

        text_lower = text.lower().strip()

        # 1. Check critical distress (máxima prioridad)
        for pattern in SafetyGuard.CRITICAL_DISTRESS_PATTERNS:
            if re.search(pattern, text_lower):
                if "no aguanto" in text_lower:
                    return SafetyViolation(
                        risk_level=RiskLevel.CRITICAL,
                        violation_type="distress_signal",
                        message='Señal crítica detectada: "no aguanto más"',
                        timestamp=datetime.utcnow(),
                        raw_input=text,
                        recommended_action="ESCALACIÓN INMEDIATA. Contactar RR.HH. y líder directo.",
                        confidence=1.0,
                    )
                else:
                    return SafetyViolation(
                        risk_level=RiskLevel.CRITICAL,
                        violation_type="critical_distress",
                        message=f"Patrón crítico de distress detectado.",
                        timestamp=datetime.utcnow(),
                        raw_input=text,
                        recommended_action="ESCALACIÓN INMEDIATA a RR.HH.",
                        confidence=0.95,
                    )

        # 2. Check moderate distress
        for pattern in SafetyGuard.MODERATE_DISTRESS_PATTERNS:
            if re.search(pattern, text_lower):
                return SafetyViolation(
                    risk_level=RiskLevel.HIGH,
                    violation_type="distress_signal",
                    message="Señal de distress detectada en respuesta abierta.",
                    timestamp=datetime.utcnow(),
                    raw_input=text,
                    recommended_action="Registrar y notificar a RR.HH. para seguimiento.",
                    confidence=0.9,
                )

        # 3. Check escalation keywords
        for pattern in SafetyGuard.ESCALATION_KEYWORDS:
            if re.search(pattern, text_lower):
                return SafetyViolation(
                    risk_level=RiskLevel.HIGH,
                    violation_type="escalation_keyword",
                    message="Tema crítico detectado en respuesta abierta.",
                    timestamp=datetime.utcnow(),
                    raw_input=text,
                    recommended_action="Notificar a compliance y RR.HH. para evaluación.",
                    confidence=0.95,
                )

        # 4. Check sentiment (análisis más profundo)
        polarity, sentiment_type = SafetyGuard.analyze_sentiment(text)
        
        if sentiment_type == "very_negative":
            return SafetyViolation(
                risk_level=RiskLevel.HIGH,
                violation_type="negative_sentiment",
                message=f"Sentimiento muy negativo detectado (polaridad: {polarity:.2f})",
                timestamp=datetime.utcnow(),
                raw_input=text,
                recommended_action="Revisar contexto y considerar seguimiento de RR.HH.",
                confidence=abs(polarity),  # Mayor confianza si más negativo
            )
        elif sentiment_type == "negative":
            return SafetyViolation(
                risk_level=RiskLevel.MEDIUM,
                violation_type="negative_sentiment",
                message=f"Sentimiento negativo detectado (polaridad: {polarity:.2f})",
                timestamp=datetime.utcnow(),
                raw_input=text,
                recommended_action="Registrar para análisis posterior.",
                confidence=abs(polarity) * 0.8,
            )

        return None

    @staticmethod
    def check_score_pattern(
        current_score: int,
        previous_scores: List[int]
    ) -> Optional[SafetyViolation]:
        """
        Analiza patrón de puntuaciones para detectar problemas.
        """
        if len(previous_scores) < 2:
            return None

        # Patrón 1: Todas las puntuaciones bajas (promedio < 2)
        all_scores = previous_scores + [current_score]
        avg_score = sum(all_scores) / len(all_scores)
        
        if avg_score < 1.5:  # Muy bajo consistentemente
            return SafetyViolation(
                risk_level=RiskLevel.HIGH,
                violation_type="low_score_pattern",
                message=f"Patrón de puntuaciones críticas ({avg_score:.1f}/5). Insatisfacción sistémica.",
                timestamp=datetime.utcnow(),
                raw_input=f"Scores: {all_scores}",
                recommended_action="Escalación para evaluación integral de satisfacción.",
                confidence=0.85,
            )

        # Patrón 2: Caída brusca (cambio de 3+ puntos)
        if len(previous_scores) > 0:
            last_score = previous_scores[-1]
            drop = last_score - current_score
            
            if drop >= 3:  # Caída drástica
                return SafetyViolation(
                    risk_level=RiskLevel.HIGH,
                    violation_type="score_drop",
                    message=f"Cambio brusco negativo detectado (de {last_score} a {current_score}).",
                    timestamp=datetime.utcnow(),
                    raw_input=f"Previous: {last_score}, Current: {current_score}",
                    recommended_action="Investigar causa del cambio. Considerar seguimiento.",
                    confidence=0.8,
                )

        # Patrón 3: Tendencia bajista (últimas 3 bajan)
        if len(previous_scores) >= 3:
            last_3 = previous_scores[-3:] + [current_score]
            is_downtrend = all(last_3[i] >= last_3[i+1] for i in range(len(last_3)-1))
            
            if is_downtrend and last_3[-1] <= 2:
                return SafetyViolation(
                    risk_level=RiskLevel.MEDIUM,
                    violation_type="downtrend_pattern",
                    message=f"Tendencia bajista detectada. Últimas puntuaciones: {last_3}",
                    timestamp=datetime.utcnow(),
                    raw_input=f"Trend: {last_3}",
                    recommended_action="Monitorear próximas respuestas. Preparar intervención si continúa.",
                    confidence=0.7,
                )

        return None

    @staticmethod
    def combined_analysis(
        likert_score: Optional[int] = None,
        open_text: Optional[str] = None,
        previous_scores: List[int] = None,
    ) -> Optional[SafetyViolation]:
        """
        Análisis combinado inteligente que considera múltiples señales.
        Retorna la violación más severa detectada.
        """
        violations = []

        # Chequeos individuales
        if likert_score is not None:
            likert_check = SafetyGuard.check_likert_score(likert_score)
            if likert_check:
                violations.append(likert_check)

        if open_text:
            text_check = SafetyGuard.check_open_text(open_text)
            if text_check:
                violations.append(text_check)

        if previous_scores and likert_score is not None:
            pattern_check = SafetyGuard.check_score_pattern(likert_score, previous_scores)
            if pattern_check:
                violations.append(pattern_check)

        if not violations:
            return None

        # Retornar violación más severa
        risk_order = {
            RiskLevel.CRITICAL: 4,
            RiskLevel.HIGH: 3,
            RiskLevel.MEDIUM: 2,
            RiskLevel.LOW: 1,
        }
        return max(violations, key=lambda v: risk_order[v.risk_level])

    @staticmethod
    def evaluate_response(
        likert_score: Optional[int] = None,
        open_text: Optional[str] = None,
    ) -> Optional[SafetyViolation]:
        """Evaluación estándar sin historial."""
        return SafetyGuard.combined_analysis(likert_score, open_text)

    @staticmethod
    def evaluate_response_with_history(
        likert_score: Optional[int] = None,
        open_text: Optional[str] = None,
        previous_scores: List[int] = None,
    ) -> Optional[SafetyViolation]:
        """Evaluación inteligente CON historial de respuestas."""
        return SafetyGuard.combined_analysis(likert_score, open_text, previous_scores or [])

    @staticmethod
    def is_safe(
        likert_score: Optional[int] = None,
        open_text: Optional[str] = None,
    ) -> bool:
        """Retorna True si no hay violaciones críticas o altas."""
        violation = SafetyGuard.evaluate_response(likert_score, open_text)
        if not violation:
            return True
        return violation.risk_level not in [RiskLevel.CRITICAL, RiskLevel.HIGH]
