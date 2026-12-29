import re
from datetime import date, time
from enum import Enum
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field, field_validator


class RolUsuario(str, Enum):
    ADMIN = "ADMIN"
    PSICOLOGA = "PSICOLOGA"
    ALUMNO = "ALUMNO"


class EstadoCita(str, Enum):
    PENDIENTE = "PENDIENTE"
    ASISTIO = "ASISTIO"
    NO_ASISTIO = "NO_ASISTIO"
    CANCELADA = "CANCELADA"


PROGRAMAS_ESTUDIO = [
    "Administración de Redes y Comunicaciones",
    "Contabilidad",
    "Enfermería Técnica",
    "Cosmética Dermatológica",
]


class UsuarioCrearRequest(BaseModel):
    nombres: str = Field(..., min_length=2, max_length=100)
    apellidos: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72)
    rol: RolUsuario


class AlumnoRegistroRequest(BaseModel):
    nombres: str = Field(..., min_length=2, max_length=100)
    apellidos: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72)

    @field_validator("nombres", "apellidos")
    @classmethod
    def solo_texto(cls, v: str) -> str:
        limpio = v.strip()
        if len(limpio) < 2:
            raise ValueError("Debe tener al menos 2 caracteres.")
        return limpio


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class HorarioCrearRequest(BaseModel):
    psicologa_id: UUID
    fecha: date
    hora_inicio: time
    hora_fin: time
    cupos_totales: int = Field(..., gt=0, le=50)

    @field_validator("hora_fin")
    @classmethod
    def validar_rango_hora(cls, v: time, info):
        hora_inicio = info.data.get("hora_inicio")
        if hora_inicio and v <= hora_inicio:
            raise ValueError("La hora de fin debe ser mayor que la hora de inicio.")
        return v


class CitaReservarRequest(BaseModel):
    horario_id: UUID
    alumno_id: UUID
    programa_id: int = Field(..., gt=0)
    celular: str

    @field_validator("celular")
    @classmethod
    def validar_celular_pe(cls, v: str) -> str:
        limpio = v.strip()
        if not re.fullmatch(r"9\d{8}", limpio):
            raise ValueError("El celular debe tener 9 dígitos y empezar con 9.")
        return limpio


class CitaAtencionRequest(BaseModel):
    estado: EstadoCita
    diagnostico: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("diagnostico")
    @classmethod
    def validar_diagnostico(cls, v: Optional[str], info):
        estado = info.data.get("estado")
        if estado == EstadoCita.ASISTIO and (not v or len(v.strip()) < 5):
            raise ValueError("Si el alumno asistió, debe ingresar un diagnóstico profesional (mínimo 5 caracteres).")
        return v.strip() if v else None