import random
from datetime import date, time
import pandas as pd
import streamlit as st
from pydantic import ValidationError

from modelos import (
    RolUsuario,
    EstadoCita,
    UsuarioCrearRequest,
    AlumnoRegistroRequest,
    LoginRequest,
    HorarioCrearRequest,
    CitaReservarRequest,
    CitaAtencionRequest,
)
import servicios

st.set_page_config(
    page_title="SICP - Instituto Ramiro Prialé Prialé",
    page_icon="🧠",
    layout="wide",
)

# --- ESTADO DE SESIÓN ---
if "usuario" not in st.session_state:
    st.session_state.usuario = None
if "captcha_a" not in st.session_state:
    st.session_state.captcha_a = random.randint(2, 9)
    st.session_state.captcha_b = random.randint(2, 9)


def regenerar_captcha():
    st.session_state.captcha_a = random.randint(2, 9)
    st.session_state.captcha_b = random.randint(2, 9)


def cerrar_sesion():
    st.session_state.usuario = None
    st.rerun()


# =========================================================================
# PANTALLA DE ACCESO (LOGIN / REGISTRO ALUMNO / VERIFICACIÓN DE CORREO)
# =========================================================================
def vista_acceso():
    st.title("🧠 Sistema de Citas Psicológicas (SICP)")
    st.caption("Instituto de Educación Superior Tecnológico Público Ramiro Prialé Prialé")

    tab_login, tab_registro, tab_verificar = st.tabs(
        ["Iniciar Sesión", "Registro de Alumno", "Validar Correo"]
    )

    with tab_login:
        with st.form("form_login"):
            email = st.text_input("Correo electrónico")
            password = st.text_input("Contraseña", type="password")
            submitted = st.form_submit_button("Ingresar", use_container_width=True)
            if submitted:
                try:
                    datos = LoginRequest(email=email, password=password)
                    user = servicios.autenticar_usuario(datos.email, datos.password)
                    if user:
                        st.session_state.usuario = user
                        st.rerun()
                    else:
                        st.error("Credenciales incorrectas o usuario inactivo.")
                except ValidationError as e:
                    st.error(f"Validación fallida: {e.errors()[0]['msg']}")
                except Exception as e:
                    st.error(str(e))

    with tab_registro:
        st.subheader("Crear cuenta de Alumno")
        with st.form("form_registro_alumno"):
            col1, col2 = st.columns(2)
            nombres = col1.text_input("Nombres")
            apellidos = col2.text_input("Apellidos")
            email_r = st.text_input("Correo electrónico institucional o personal")
            password_r = st.text_input("Contraseña (mínimo 8 caracteres)", type="password")

            # Validación humana (Anti-bot)
            st.markdown(
                f"**Verificación humana:** ¿Cuánto es **{st.session_state.captcha_a} + {st.session_state.captcha_b}**?"
            )
            respuesta_captcha = st.number_input("Respuesta", min_value=0, max_value=50, step=1)
            btn_reg = st.form_submit_button("Registrarme", use_container_width=True)

            if btn_reg:
                if respuesta_captcha != (st.session_state.captcha_a + st.session_state.captcha_b):
                    st.error("Verificación humana incorrecta. Intente nuevamente.")
                    regenerar_captcha()
                else:
                    try:
                        datos = AlumnoRegistroRequest(
                            nombres=nombres,
                            apellidos=apellidos,
                            email=email_r,
                            password=password_r,
                        )
                        servicios.registrar_alumno(datos)
                        st.success(
                            "Registro exitoso. El administrador revisará su solicitud y le enviará "
                            "el código de validación a su correo electrónico."
                        )
                        regenerar_captcha()
                    except ValidationError as e:
                        st.error(f"Error en formulario: {e.errors()[0]['msg']}")
                    except Exception as e:
                        st.error(f"No se pudo registrar: {e}")

    with tab_verificar:
        st.subheader("Validar correo electrónico")
        with st.form("form_validar_correo"):
            token = st.text_input("Ingrese el código / token de verificación")
            btn_val = st.form_submit_button("Validar correo")
            if btn_val:
                if not token.strip():
                    st.error("Debe ingresar un token válido.")
                else:
                    res = servicios.verificar_correo_alumno(token)
                    if res:
                        st.success("¡Correo verificado correctamente! Ya puede iniciar sesión.")
                    else:
                        st.error("Token inválido o ya utilizado.")


# =========================================================================
# 1. INTERFACE DE PSICÓLOGA
# =========================================================================
def vista_psicologa(user: dict):
    st.title(f"👩‍⚕️ Panel de Psicóloga — {user['nombres']} {user['apellidos']}")
    tab_horarios, tab_citas = st.tabs(["Configurar Horarios y Cupos", "Mis Citas y Diagnósticos"])

    with tab_horarios:
        st.subheader("Publicar nuevo horario de atención")
        with st.form("form_horario"):
            col1, col2, col3, col4 = st.columns(4)
            fecha = col1.date_input("Día de atención", min_value=date.today())
            hora_inicio = col2.time_input("Hora inicio", value=time(9, 0))
            hora_fin = col3.time_input("Hora fin", value=time(13, 0))
            cupos = col4.number_input("Cantidad de alumnos (cupos)", min_value=1, max_value=50, value=5)
            btn_h = st.form_submit_button("Publicar horario", use_container_width=True)

            if btn_h:
                try:
                    datos = HorarioCrearRequest(
                        psicologa_id=user["id"],
                        fecha=fecha,
                        hora_inicio=hora_inicio,
                        hora_fin=hora_fin,
                        cupos_totales=int(cupos),
                    )
                    servicios.crear_horario(datos)
                    st.success("Horario publicado correctamente.")
                except ValidationError as e:
                    st.error(f"Validación: {e.errors()[0]['msg']}")
                except Exception as e:
                    st.error(f"Error al guardar horario: {e}")

    with tab_citas:
        st.subheader("Registro de asistencia y diagnóstico profesional")
        citas = servicios.listar_citas_psicologa(user["id"])
        if not citas:
            st.info("Aún no tiene citas reservadas.")
            return

        for c in citas:
            alumno = c.get("usuarios") or {}
            prog = (c.get("programas_estudio") or {}).get("nombre", "-")
            hor = c.get("horarios_disponibles") or {}
            titulo = (
                f"{hor.get('fecha')} | {hor.get('hora_inicio')} - {hor.get('hora_fin')} | "
                f"{alumno.get('nombres', '')} {alumno.get('apellidos', '')} ({c['estado']})"
            )
            with st.expander(titulo):
                st.write(f"**Programa:** {prog} | **Celular:** {c['celular']} | **Correo:** {alumno.get('email', '-')}")
                with st.form(f"form_atencion_{c['id']}"):
                    opciones = [e.value for e in EstadoCita]
                    idx = opciones.index(c["estado"]) if c["estado"] in opciones else 0
                    nuevo_estado = st.selectbox("Asistencia", opciones, index=idx)
                    diagnostico = st.text_area(
                        "Diagnóstico / apreciación profesional",
                        value=c.get("diagnostico") or "",
                        height=100,
                    )
                    btn_save = st.form_submit_button("Guardar atención")
                    if btn_save:
                        try:
                            datos = CitaAtencionRequest(
                                estado=EstadoCita(nuevo_estado),
                                diagnostico=diagnostico,
                            )
                            servicios.registrar_atencion_cita(c["id"], datos)
                            st.success("Asistencia y diagnóstico actualizados.")
                            st.rerun()
                        except ValidationError as e:
                            st.error(f"Validación: {e.errors()[0]['msg']}")
                        except Exception as e:
                            st.error(str(e))


# =========================================================================
# 2. INTERFACE DEL ALUMNO
# =========================================================================
def vista_alumno(user: dict):
    st.title(f"🎓 Portal del Alumno — {user['nombres']} {user['apellidos']}")
    st.subheader("Horarios disponibles para reservar cita psicológica")

    horarios = servicios.listar_horarios_disponibles()
    programas = servicios.obtener_programas()

    if not horarios:
        st.warning("No hay horarios con cupos disponibles por el momento.")
        return

    opciones_horario = {}
    for h in horarios:
        psi = h.get("usuarios") or {}
        etiqueta = (
            f"{h['fecha']} | {h['hora_inicio']} - {h['hora_fin']} | "
            f"Psic. {psi.get('nombres', '')} {psi.get('apellidos', '')} | "
            f"Cupos disponibles: {h['cupos_disponibles']}"
        )
        opciones_horario[etiqueta] = h["id"]

    opciones_programa = {p["nombre"]: p["id"] for p in programas}

    with st.form("form_reserva_alumno"):
        sel_horario = st.selectbox("Seleccione un horario disponible", list(opciones_horario.keys()))
        col1, col2 = st.columns(2)
        celular = col1.text_input("Número de celular (9 dígitos)", max_chars=9)
        sel_programa = col2.selectbox("Programa de estudios", list(opciones_programa.keys()))

        # Validación humana (Anti-bot)
        st.markdown(
            f"**Verificación humana:** ¿Cuánto es **{st.session_state.captcha_a} + {st.session_state.captcha_b}**?"
        )
        resp_cap = st.number_input("Respuesta", min_value=0, max_value=50, step=1)
        btn_res = st.form_submit_button("Confirmar reserva", use_container_width=True)

        if btn_res:
            if resp_cap != (st.session_state.captcha_a + st.session_state.captcha_b):
                st.error("Validación humana incorrecta.")
                regenerar_captcha()
            else:
                try:
                    datos = CitaReservarRequest(
                        horario_id=opciones_horario[sel_horario],
                        alumno_id=user["id"],
                        programa_id=opciones_programa[sel_programa],
                        celular=celular,
                    )
                    res = servicios.reservar_cita(datos)
                    st.success(f"¡Cita reservada con éxito! Cupos restantes en ese horario: {res['cupos_restantes']}")
                    regenerar_captcha()
                    st.rerun()
                except ValidationError as e:
                    st.error(f"Validación: {e.errors()[0]['msg']}")
                except Exception as e:
                    st.error(f"Error al reservar cita: {e}")


# =========================================================================
# 3. INTERFACE DE ADMINISTRADOR
# =========================================================================
def vista_admin(user: dict):
    st.title("🛠️ Panel de Administrador — SICP-IRPP")
    tab_dash, tab_users, tab_tokens = st.tabs(
        ["Dashboard de Atenciones", "Gestión de Usuarios", "Tokens de Validación"]
    )

    with tab_dash:
        st.subheader("Indicadores de atención por Psicóloga, Mes y Semana")
        data = servicios.obtener_dashboard_admin()
        if not data:
            st.info("No hay datos de atenciones registrados todavía.")
        else:
            df = pd.DataFrame(data)
            df["mes"] = df["mes"].astype(str)
            df["semana"] = df["semana"].astype(str)

            col_f1, col_f2 = st.columns(2)
            meses = ["Todos"] + sorted(df["mes"].unique().tolist())
            semanas = ["Todas"] + sorted(df["semana"].unique().tolist())
            mes_sel = col_f1.selectbox("Filtrar por mes", meses)
            sem_sel = col_f2.selectbox("Filtrar por semana", semanas)

            if mes_sel != "Todos":
                df = df[df["mes"] == mes_sel]
            if sem_sel != "Todas":
                df = df[df["semana"] == sem_sel]

            total_citas = int(df["total_citas"].sum())
            atendidos = int(df["atendidos"].sum())
            no_atendidos = int(df["no_atendidos"].sum())
            pendientes = int(df["pendientes"].sum())
            tasa_asistencia = (atendidos / total_citas * 100) if total_citas > 0 else 0

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Total Citas", total_citas)
            m2.metric("Atendidos", atendidos, f"{tasa_asistencia:.1f}%")
            m3.metric("No Atendidos", no_atendidos)
            m4.metric("Pendientes", pendientes)

            st.markdown("#### Atenciones por Psicóloga")
            resumen_psi = df.groupby("psicologa")[["atendidos", "no_atendidos", "pendientes"]].sum()
            st.bar_chart(resumen_psi)

            st.markdown("#### Detalle semanal / mensual")
            st.dataframe(df, use_container_width=True)

    with tab_users:
        st.subheader("Crear nuevo usuario (Psicóloga / Administrador)")
        with st.form("form_crear_usuario"):
            col1, col2 = st.columns(2)
            nombres = col1.text_input("Nombres")
            apellidos = col2.text_input("Apellidos")
            col3, col4, col5 = st.columns(3)
            email = col3.text_input("Correo electrónico")
            password = col4.text_input("Contraseña inicial (mín. 8 caracteres)", type="password")
            rol = col5.selectbox("Rol", [RolUsuario.PSICOLOGA.value, RolUsuario.ADMIN.value])
            btn_u = st.form_submit_button("Crear usuario", use_container_width=True)

            if btn_u:
                try:
                    datos = UsuarioCrearRequest(
                        nombres=nombres,
                        apellidos=apellidos,
                        email=email,
                        password=password,
                        rol=RolUsuario(rol),
                    )
                    servicios.crear_usuario_admin(datos, user["id"])
                    st.success(f"Usuario {rol} creado correctamente.")
                    st.rerun()
                except ValidationError as e:
                    st.error(f"Validación: {e.errors()[0]['msg']}")
                except Exception as e:
                    st.error(f"Error al crear usuario: {e}")

        st.markdown("#### Usuarios registrados")
        usuarios = servicios.listar_usuarios()
        if usuarios:
            st.dataframe(pd.DataFrame(usuarios), use_container_width=True)

    with tab_tokens:
        st.subheader("Tokens de validación pendientes (Alumnos)")
        pendientes = servicios.listar_tokens_pendientes()

        if not pendientes:
            st.success("No hay alumnos pendientes de validación en este momento.")
        else:
            st.caption("Copie el token con el botón de la esquina derecha de cada recuadro y envíelo al correo del alumno.")
            for alumno in pendientes:
                nombre_completo = f"{alumno['nombres']} {alumno['apellidos']}"
                with st.expander(f"📧 {nombre_completo} — {alumno['email']}", expanded=True):
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        st.write(f"**Correo:** {alumno['email']}")
                        st.code(alumno["token_verificacion"], language=None)
                    with col2:
                        st.write("")
                        if st.button("Validar ahora", key=f"val_{alumno['id']}", use_container_width=True):
                            servicios.aprobar_alumno_manual(alumno["id"])
                            st.success(f"Cuenta de {nombre_completo} validada.")
                            st.rerun()


# =========================================================================
# ENRUTADOR PRINCIPAL
# =========================================================================
if st.session_state.usuario is None:
    vista_acceso()
else:
    user = st.session_state.usuario
    with st.sidebar:
        st.markdown(f"**Usuario:** {user['nombres']} {user['apellidos']}")
        st.markdown(f"**Rol:** `{user['rol']}`")
        if st.button("Cerrar sesión", use_container_width=True):
            cerrar_sesion()

    if user["rol"] == "PSICOLOGA":
        vista_psicologa(user)
    elif user["rol"] == "ALUMNO":
        vista_alumno(user)
    elif user["rol"] == "ADMIN":
        vista_admin(user)