import secrets
from datetime import datetime, timezone
from typing import Optional
import bcrypt
from supabase import create_client, Client

from modelos import (
    UsuarioCrearRequest,
    AlumnoRegistroRequest,
    HorarioCrearRequest,
    CitaReservarRequest,
    CitaAtencionRequest,
)

# --- CONEXIÓN DIRECTA A SUPABASE (sin .env) ---
SUPABASE_URL = "https://aabhqpinlikrajyxbvng.supabase.co"
SUPABASE_KEY = "sb_publishable_ylWir-SVZnCgxR3AuATf_Q_dV3PhG1M"

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)


# --- SEGURIDAD ---
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


# --- AUTENTICACIÓN ---
def autenticar_usuario(email: str, password: str) -> Optional[dict]:
    res = (
        supabase.table("usuarios")
        .select("*")
        .eq("email", email.lower().strip())
        .eq("activo", True)
        .limit(1)
        .execute()
    )
    if not res.data:
        return None
    user = res.data[0]
    if not verify_password(password, user["password_hash"]):
        return None
    if user["rol"] == "ALUMNO" and not user["email_verificado"]:
        raise ValueError("Su cuenta aún está pendiente de validación por el administrador.")
    user.pop("password_hash", None)
    return user


# --- ADMINISTRADOR ---
def crear_usuario_admin(datos: UsuarioCrearRequest, admin_id: str):
    payload = {
        "nombres": datos.nombres.strip(),
        "apellidos": datos.apellidos.strip(),
        "email": datos.email.lower(),
        "password_hash": hash_password(datos.password),
        "rol": datos.rol.value,
        "email_verificado": True,
        "creado_por": admin_id,
    }
    return supabase.table("usuarios").insert(payload).execute().data


def listar_usuarios():
    return (
        supabase.table("usuarios")
        .select("id, nombres, apellidos, email, rol, email_verificado, activo, creado_en")
        .order("creado_en", desc=True)
        .execute()
        .data
    )


def listar_tokens_pendientes():
    """Lista los alumnos registrados que aún no han validado su correo."""
    return (
        supabase.table("usuarios")
        .select("id, nombres, apellidos, email, token_verificacion, creado_en")
        .eq("rol", "ALUMNO")
        .eq("email_verificado", False)
        .order("creado_en", desc=True)
        .execute()
        .data
    )


def aprobar_alumno_manual(alumno_id: str):
    """Permite al administrador validar directamente al alumno."""
    return (
        supabase.table("usuarios")
        .update({"email_verificado": True, "token_verificacion": None})
        .eq("id", alumno_id)
        .eq("rol", "ALUMNO")
        .execute()
        .data
    )


def obtener_dashboard_admin(mes: Optional[str] = None, semana: Optional[str] = None):
    query = supabase.table("vw_dashboard_atenciones").select("*")
    if mes:
        query = query.eq("mes", mes)
    if semana:
        query = query.eq("semana", semana)
    return query.execute().data


# --- ALUMNO ---
def registrar_alumno(datos: AlumnoRegistroRequest):
    token = secrets.token_urlsafe(16)
    payload = {
        "nombres": datos.nombres.strip(),
        "apellidos": datos.apellidos.strip(),
        "email": datos.email.lower(),
        "password_hash": hash_password(datos.password),
        "rol": "ALUMNO",
        "email_verificado": False,
        "token_verificacion": token,
    }
    res = supabase.table("usuarios").insert(payload).execute().data
    return {"usuario": res[0], "token_verificacion": token}


def verificar_correo_alumno(token: str):
    res = (
        supabase.table("usuarios")
        .update({"email_verificado": True, "token_verificacion": None})
        .eq("token_verificacion", token.strip())
        .eq("rol", "ALUMNO")
        .execute()
    )
    return res.data


def obtener_programas():
    return supabase.table("programas_estudio").select("id, nombre").order("id").execute().data


def listar_horarios_disponibles():
    return (
        supabase.table("horarios_disponibles")
        .select("id, fecha, hora_inicio, hora_fin, cupos_disponibles, usuarios(nombres, apellidos)")
        .gt("cupos_disponibles", 0)
        .eq("activo", True)
        .order("fecha")
        .execute()
        .data
    )


def reservar_cita(datos: CitaReservarRequest):
    return supabase.rpc(
        "reservar_cita_atomica",
        {
            "p_horario_id": str(datos.horario_id),
            "p_alumno_id": str(datos.alumno_id),
            "p_programa_id": datos.programa_id,
            "p_celular": datos.celular,
        },
    ).execute().data


# --- PSICÓLOGA ---
def crear_horario(datos: HorarioCrearRequest):
    payload = {
        "psicologa_id": str(datos.psicologa_id),
        "fecha": datos.fecha.isoformat(),
        "hora_inicio": datos.hora_inicio.isoformat(),
        "hora_fin": datos.hora_fin.isoformat(),
        "cupos_totales": datos.cupos_totales,
        "cupos_disponibles": datos.cupos_totales,
    }
    return supabase.table("horarios_disponibles").insert(payload).execute().data


def listar_citas_psicologa(psicologa_id: str):
    horarios = (
        supabase.table("horarios_disponibles")
        .select("id")
        .eq("psicologa_id", psicologa_id)
        .execute()
        .data
    )
    if not horarios:
        return []
    ids_horarios = [h["id"] for h in horarios]
    return (
        supabase.table("citas")
        .select(
            "id, celular, estado, diagnostico, fecha_atencion, "
            "usuarios(nombres, apellidos, email), "
            "programas_estudio(nombre), "
            "horarios_disponibles(fecha, hora_inicio, hora_fin)"
        )
        .in_("horario_id", ids_horarios)
        .order("creado_en", desc=True)
        .execute()
        .data
    )


def registrar_atencion_cita(cita_id: str, datos: CitaAtencionRequest):
    payload = {
        "estado": datos.estado.value,
        "diagnostico": datos.diagnostico,
        "fecha_atencion": datetime.now(timezone.utc).isoformat(),
    }
    return supabase.table("citas").update(payload).eq("id", cita_id).execute().data