/* ==================== SGR Móvil – etapa inicial ==================== */

const API_BASE = "/api/v1";
const TOKEN_KEY = "sgr_movil_token";
const PAGE_SIZE = 20;
const MAX_UPLOAD_BYTES = 1.8 * 1024 * 1024;

function tokenGuardado() {
  try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
}

function guardarToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch { /* La sesión sigue disponible en esta página. */ }
}

const estado = {
  token: tokenGuardado(),
  user: null,
  compromisos: [],
  offset: 0,
  hasMore: false,
  consulta: null,
  periodo: "",
  detalleConsulta: null,
  detalle: null,
  envioEvidencia: null,
  cerrarEntryId: null,
  cerrarArchivo: null,
  cerrarPreviewUrl: null,
  evidenceObjectUrls: [],
};

function apiHeaders(includeJson = true) {
  const headers = {};
  if (includeJson) {
    headers["Content-Type"] = "application/json";
  }
  if (estado.token) {
    headers.Authorization = `Bearer ${estado.token}`;
  }
  return headers;
}

async function fetchApi(path, options = {}, includeJson = true) {
  const token = estado.token;
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    cache: "no-store",
    credentials: "omit",
    headers: {
      ...apiHeaders(includeJson),
      ...options.headers,
    },
  });

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : null;

  if (
    response.status === 401
    && token === estado.token
    && ["token_invalido", "no_autenticado"].includes(data?.code)
  ) {
    limpiarSesion();
    ir("pantalla-login");
    return { response, data: null };
  }

  return { response, data };
}

function ir(idPantalla) {
  if (idPantalla !== "pantalla-evidencia") liberarEnvioEvidencia();
  document.querySelectorAll(".pantalla").forEach((pantalla) => {
    pantalla.classList.toggle("active", pantalla.id === idPantalla);
  });
  const seleccion = {
    "pantalla-lista": "nav-agenda", "pantalla-avisos": "nav-avisos", "pantalla-perfil": "nav-perfil",
  }[idPantalla];
  const nav = document.getElementById("nav-movil");
  nav.hidden = !seleccion;
  nav.querySelectorAll("button").forEach(boton => {
    if (boton.id === seleccion) boton.setAttribute("aria-current", "page");
    else boton.removeAttribute("aria-current");
  });
  document.body.classList.toggle("con-nav-movil", Boolean(seleccion));
  window.scrollTo(0, 0);
}

function mostrarToast(texto) {
  const toast = document.getElementById("toast");
  toast.textContent = texto;
  toast.classList.add("mostrar");
  window.clearTimeout(mostrarToast.timer);
  mostrarToast.timer = window.setTimeout(() => {
    toast.classList.remove("mostrar");
  }, 3000);
}

function mostrarErrorGlobal(id, texto) {
  const elemento = document.getElementById(id);
  elemento.textContent = texto;
  elemento.hidden = false;
}

function ocultarErrorGlobal(id) {
  const elemento = document.getElementById(id);
  elemento.textContent = "";
  elemento.hidden = true;
}

function mostrarErrorCampo(idCampo, idError, texto) {
  document.getElementById(idCampo).setAttribute("aria-invalid", "true");
  const error = document.getElementById(idError);
  error.textContent = texto;
  error.hidden = false;
}

function ocultarErrorCampo(idCampo, idError) {
  document.getElementById(idCampo).removeAttribute("aria-invalid");
  const error = document.getElementById(idError);
  error.textContent = "";
  error.hidden = true;
}

function textoErrorCampo(mensaje) {
  return Array.isArray(mensaje) ? mensaje.join(". ") : String(mensaje);
}

function crearElemento(etiqueta, clase, texto) {
  const elemento = document.createElement(etiqueta);
  if (clase) {
    elemento.className = clase;
  }
  if (texto !== undefined) {
    elemento.textContent = texto;
  }
  return elemento;
}

function crearCampo(etiqueta, valor) {
  const fila = crearElemento("div", "detalle-campo");
  const texto = valor === null || valor === undefined ? "" : String(valor).trim();
  if (!texto || texto === "—") {
    fila.hidden = true;
    return fila;
  }
  const nombre = crearElemento("strong", "", `${etiqueta}:`);
  fila.append(nombre, document.createTextNode(` ${texto}`));
  return fila;
}

function crearSeccion(titulo) {
  const seccion = crearElemento("section", "detalle-seccion");
  seccion.append(crearElemento("h3", "detalle-seccion-titulo", titulo));
  return seccion;
}

function mostrarProgreso(id, texto) {
  const progreso = document.getElementById(id);
  progreso.textContent = texto;
  progreso.hidden = false;
}

function ocultarProgreso(id) {
  const progreso = document.getElementById(id);
  progreso.textContent = "";
  progreso.hidden = true;
}

function mostrarErrorEnvio(id, texto, retry) {
  const contenedor = document.getElementById(id);
  contenedor.replaceChildren();
  contenedor.append(crearElemento("span", "", texto));
  const boton = crearElemento("button", "btn soft", "Reintentar");
  boton.type = "button";
  boton.addEventListener("click", retry);
  contenedor.append(boton);
  contenedor.hidden = false;
}

function ocultarErrorEnvio(id) {
  const contenedor = document.getElementById(id);
  contenedor.replaceChildren();
  contenedor.hidden = true;
}

function pintarErrores(errors, prefijo) {
  Object.entries(errors || {}).forEach(([campo, mensaje]) => {
    const input = document.getElementById(`${prefijo}-${campo}`);
    const error = document.getElementById(`${prefijo}-${campo}-err`);
    if (input) {
      input.setAttribute("aria-invalid", "true");
    }
    if (error) {
      error.textContent = textoErrorCampo(mensaje);
      error.hidden = false;
    }
  });
}

function limpiarSesion() {
  estado.consulta?.abort();
  estado.consulta = null;
  estado.detalleConsulta?.abort();
  estado.detalleConsulta = null;
  liberarImagenesEvidencia();
  estado.token = null;
  estado.user = null;
  estado.compromisos = [];
  estado.offset = 0;
  estado.hasMore = false;
  estado.periodo = "";
  document.getElementById("input-busca").value = "";
  document.getElementById("filtro-vencidos").checked = false;
  document.getElementById("filtro-estado").value = "";
  document.getElementById("filtro-periodo").disabled = true;
  document.getElementById("lista-compromisos").replaceChildren();
  actualizarResumen();
  sincronizarChips();
  guardarToken(null);
}

async function cerrarSesion() {
  const token = estado.token;
  limpiarSesion();
  document.getElementById("form-login").reset();
  ir("pantalla-login");

  if (token) {
    try {
      await fetch(`${API_BASE}/auth/logout/`, {
        method: "POST",
        credentials: "omit",
        headers: { Authorization: `Bearer ${token}` },
      });
    } catch {
      // El cierre local sigue siendo válido aunque falle la red.
    }
  }
}

function actualizarUsuario() {
  const nombre = estado.user?.full_name || estado.user?.username || "";
  document.getElementById("agenda-usuario").textContent =
    [nombre, estado.user?.delegation].filter(Boolean).join(" · ");
  document.getElementById("btn-perfil").textContent = nombre.trim().split(/\s+/)
    .slice(0, 2).map(palabra => palabra[0]).join("").toLocaleUpperCase("es-CL");
}

async function handleLogin(event) {
  event.preventDefault();
  const boton = document.getElementById("login-btn");
  const usuario = document.getElementById("login-username");
  const clave = document.getElementById("login-password");

  ocultarErrorGlobal("login-global-err");
  ocultarErrorCampo("login-username", "login-username-err");
  ocultarErrorCampo("login-password", "login-password-err");

  boton.disabled = true;
  boton.textContent = "Ingresando...";

  try {
    const { response, data } = await fetchApi("/auth/login/", {
      method: "POST",
      body: JSON.stringify({
        username: usuario.value.trim(),
        password: clave.value,
      }),
    });

    if (!data) throw new Error("El servidor no respondió como se esperaba.");
    if (response.ok && data.ok) {
      estado.token = data.token;
      estado.user = data.user;
      guardarToken(estado.token);
      actualizarUsuario();

      if (data.debe_cambiar_clave) {
        ir("pantalla-cambiar-clave");
      } else {
        ir("pantalla-lista");
        await cargarCompromisos(true);
      }
      return;
    }

    if (response.status === 429) {
      mostrarErrorGlobal(
        "login-global-err",
        data.message || "Demasiados intentos. Espera antes de volver a ingresar.",
      );
    } else if (data.errors) {
      pintarErrores(data.errors, "login");
    } else {
      mostrarErrorGlobal(
        "login-global-err",
        data.message || "No fue posible iniciar sesión.",
      );
    }
  } catch {
    mostrarErrorGlobal(
      "login-global-err",
      "Error de red. Verifica tu conexión e inténtalo nuevamente.",
    );
  } finally {
    boton.disabled = false;
    boton.textContent = "Ingresar";
  }
}

async function handleCambiarClave(event) {
  event.preventDefault();
  const boton = document.getElementById("cc-btn");

  ocultarErrorGlobal("cc-global-err");
  ["clave_actual", "nueva_clave", "confirmar_clave"].forEach((campo) => {
    ocultarErrorCampo(`cc-${campo}`, `cc-${campo}-err`);
  });

  boton.disabled = true;
  boton.textContent = "Cambiando...";

  try {
    const { response, data } = await fetchApi("/auth/cambiar-clave/", {
      method: "POST",
      body: JSON.stringify({
        clave_actual: document.getElementById("cc-clave_actual").value,
        nueva_clave: document.getElementById("cc-nueva_clave").value,
        confirmar_clave: document.getElementById("cc-confirmar_clave").value,
      }),
    });

    if (!response || !data) {
      return;
    }

    if (response.ok && data.ok) {
      if (data.token) {
        estado.token = data.token;
        guardarToken(estado.token);
      }
      document.getElementById("form-cambiar-clave").reset();
      mostrarToast(data.message || "Contraseña actualizada.");
      ir("pantalla-lista");
      await cargarCompromisos(true);
    } else if (data.errors) {
      pintarErrores(data.errors, "cc");
      mostrarErrorGlobal(
        "cc-global-err",
        data.message || "Corrige los datos indicados.",
      );
    } else {
      mostrarErrorGlobal(
        "cc-global-err",
        data.message || "No fue posible cambiar la contraseña.",
      );
    }
  } catch {
    mostrarErrorGlobal(
      "cc-global-err",
      "Error de red. Verifica tu conexión e inténtalo nuevamente.",
    );
  } finally {
    boton.disabled = false;
    boton.textContent = "Cambiar contraseña";
  }
}

function parametrosLista(offset = 0, limit = PAGE_SIZE) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  if (estado.periodo) params.set("periodo", estado.periodo);
  const estadoFiltro = document.getElementById("filtro-estado").value;
  if (estadoFiltro) {
    params.set("estado", estadoFiltro);
  }
  if (document.getElementById("filtro-vencidos").checked) {
    params.set("vencidos", "1");
  }
  const busca = document.getElementById("input-busca").value.trim();
  if (busca) {
    params.set("busca", busca);
  }
  return params;
}

async function cargarCompromisos(reset = true) {
  if (!estado.token || (!reset && estado.consulta)) return;
  estado.consulta?.abort();
  const consulta = new AbortController();
  estado.consulta = consulta;
  const boton = document.getElementById("btn-cargar-mas");
  const carga = document.getElementById("lista-cargando");
  const errorLista = document.getElementById("lista-error");
  document.getElementById("lista-vacia").hidden = true;
  errorLista.hidden = true;
  carga.hidden = !reset;
  boton.disabled = true;

  try {
    const params = parametrosLista(reset ? 0 : estado.offset);
    const { response, data } = await fetchApi(`/agenda/?${params}`, { signal: consulta.signal });
    if (consulta.signal.aborted || !estado.token) return;
    if (!response.ok || !data?.ok) {
      throw new Error(data?.message || "No fue posible consultar los compromisos. Revisa la conexión y reintenta.");
    }

    const resultados = Array.isArray(data.results) ? data.results : [];
    estado.compromisos = reset ? resultados : estado.compromisos.concat(resultados);
    estado.offset = Number(data.offset || 0) + resultados.length;
    estado.hasMore = Boolean(data.has_more);
    actualizarResumen(data.resumen);
    const periodo = document.getElementById("filtro-periodo");
    if (data.periodos?.length) {
      periodo.replaceChildren(...data.periodos.map(p => new Option(p.name.replace(/^Trimestre /i, ""), p.id)));
      estado.periodo = data.periodo == null ? "" : String(data.periodo);
      periodo.value = estado.periodo;
      periodo.disabled = false;
    }
    renderCompromisos();
  } catch (error) {
    if (consulta.signal.aborted) return;
    if (reset) {
      estado.compromisos = [];
      estado.hasMore = false;
      document.getElementById("lista-compromisos").replaceChildren();
      actualizarResumen();
    }
    document.getElementById("lista-error-texto").textContent = error.message;
    errorLista.hidden = false;
    document.getElementById("btn-reintentar-lista").onclick = () => cargarCompromisos(reset);
  } finally {
    if (estado.consulta === consulta) {
      estado.consulta = null;
      boton.disabled = false;
      boton.hidden = !estado.hasMore;
      carga.hidden = true;
    }
  }
}

function actualizarResumen(resumen) {
  document.getElementById("resumen-pendientes").textContent = resumen?.pendientes ?? "—";
  document.getElementById("resumen-en-proceso").textContent = resumen?.en_proceso ?? "—";
  document.getElementById("resumen-realizados").textContent = resumen?.realizados ?? "—";
}

function sincronizarChips() {
  const estadoFiltro = document.getElementById("filtro-estado").value;
  document.querySelectorAll(".agenda-chips button").forEach(boton => {
    boton.setAttribute("aria-pressed", String(boton.dataset.estado === estadoFiltro));
  });
}
function crearEtiquetaEstado(compromiso) {
  const etiquetas = {
    received: "Ingresado",
    pending: "Pendiente",
    in_progress: "En proceso",
    done: "Realizado",
    not_applicable: "No aplica",
  };
  const etiqueta = document.createElement("span");
  etiqueta.className = `estado-chip estado-${compromiso.status || "received"}`;
  etiqueta.textContent = etiquetas[compromiso.status] || compromiso.status || "Sin estado";
  return etiqueta;
}

function crearMarca(texto, clase) {
  const marca = document.createElement("span");
  marca.className = `marca ${clase}`;
  marca.textContent = texto;
  return marca;
}

function formatearFecha(fecha) {
  if (!fecha) {
    return "Sin fecha";
  }
  const [anio, mes, dia] = fecha.split("-").map(Number);
  return new Date(anio, mes - 1, dia).toLocaleDateString("es-CL");
}

function iconoAgenda(nombre) {
  return document.getElementById("iconos-agenda").content
    .querySelector(`[data-icono="${nombre}"] svg`).cloneNode(true);
}

function renderCompromisos() {
  const lista = document.getElementById("lista-compromisos");
  const fragmento = document.createDocumentFragment();

  for (const compromiso of estado.compromisos) {
    const id = compromiso.ruta || compromiso.id;
    const tarjeta = crearElemento("article", "tarjeta-compromiso");
    const abrir = crearElemento("button", "agenda-card-open");
    abrir.type = "button";
    abrir.addEventListener("click", () => verDetalle(id));
    const cabecera = crearElemento("div", "agenda-card-head");
    cabecera.append(crearElemento("span", "codigo", compromiso.code || "Sin código"),
      crearEtiquetaEstado(compromiso));
    const titulo = crearElemento("h2", "titulo", compromiso.title || "Sin título");
    const meta = crearElemento("div", "meta");
    if (compromiso.delegation_name) {
      const delegacion = crearElemento("span", "agenda-card-line");
      delegacion.append(iconoAgenda("location"), document.createTextNode(`Delegación ${compromiso.delegation_name}`));
      meta.append(delegacion);
    }
    if (compromiso.due_date) {
      const fecha = crearElemento("span", "agenda-card-line");
      const textoFecha = new Date(`${compromiso.due_date}T12:00:00`).toLocaleDateString("es-CL", {
        day: "numeric", month: "short", year: "numeric",
      });
      fecha.append(iconoAgenda("calendar"), document.createTextNode(`Vence el ${textoFecha}`));
      meta.append(fecha);
    }
    const periodoOrigen = compromiso.origin_period?.replace(/^Trimestre /i, "");
    const periodoVisible = document.getElementById("filtro-periodo").selectedOptions[0]?.textContent;
    if (periodoOrigen && periodoOrigen !== periodoVisible) {
      meta.append(crearElemento("small", "agenda-card-line", `Origen: ${periodoOrigen}`));
    }

    const marcas = document.createElement("div");
    marcas.className = "marcas";
    if (compromiso.priority) {
      marcas.append(crearMarca("Prioritaria", "marca-por-vencer"));
    }
    if (compromiso.vencida) {
      marcas.append(crearMarca("Vencido", "marca-vencido"));
    }
    if (compromiso.proxima_a_vencer) {
      marcas.append(crearMarca("Por vencer", "marca-por-vencer"));
    }

    abrir.append(cabecera, titulo, meta);
    if (marcas.childElementCount) abrir.append(marcas);
    if (!compromiso.puede_registrar_actividad) {
      const flecha = crearElemento("span", "agenda-card-arrow");
      flecha.append(iconoAgenda("arrow_right"));
      abrir.append(flecha);
    }
    tarjeta.append(abrir);
    if (compromiso.puede_registrar_actividad || compromiso.puede_adjuntar_foto) {
      const acciones = crearElemento("div", "agenda-card-actions");
      if (compromiso.puede_registrar_actividad) {
        const alta = crearElemento("button", "btn primary", "");
        alta.type = "button";
        alta.append(iconoAgenda("plus"), document.createTextNode("Registrar actividad"));
        alta.addEventListener("click", () => verDetalle(id, "actividad"));
        acciones.append(alta);
      }
      if (compromiso.puede_adjuntar_foto) {
        const foto = crearElemento("button", "btn agenda-camera");
        foto.type = "button";
        foto.setAttribute("aria-label", "Cámara: adjuntar fotografía");
        foto.append(iconoAgenda("camera"), crearElemento("span", "", "Cámara"));
        foto.addEventListener("click", () => verDetalle(id, "evidencia"));
        acciones.append(foto);
      }
      tarjeta.append(acciones);
    }
    if (!compromiso.puede_adjuntar_foto && compromiso.motivo_no_adjuntar_foto) {
      tarjeta.append(crearElemento("p", "agenda-card-restriccion", compromiso.motivo_no_adjuntar_foto));
    }
    fragmento.append(tarjeta);
  }

  lista.replaceChildren(fragmento);
  document.getElementById("lista-vacia").hidden = estado.compromisos.length !== 0;
}

function formatearFechaHora(fecha) {
  if (!fecha) {
    return "—";
  }
  return new Date(fecha).toLocaleString("es-CL");
}

function crearImagenEvidencia(url, descripcion) {
  if (!url) {
    return null;
  }
  const imagen = document.createElement("img");
  imagen.className = "detalle-imagen";
  imagen.alt = descripcion;
  imagen.loading = "lazy";
  imagen.referrerPolicy = "no-referrer";
  cargarImagenEvidencia(imagen, url);
  return imagen;
}

async function cargarImagenEvidencia(imagen, url) {
  if (!estado.token) {
    imagen.alt = `${imagen.alt} (sesión no disponible)`;
    return;
  }
  try {
    const response = await fetch(url, {
      credentials: "omit",
      headers: { Authorization: `Bearer ${estado.token}` },
    });
    if (response.status === 401) {
      limpiarSesion();
      ir("pantalla-login");
      return;
    }
    if (!response.ok) {
      imagen.alt = `${imagen.alt} (no disponible)`;
      return;
    }
    const objectUrl = URL.createObjectURL(await response.blob());
    if (!imagen.isConnected) {
      URL.revokeObjectURL(objectUrl);
      return;
    }
    estado.evidenceObjectUrls.push(objectUrl);
    imagen.src = objectUrl;
  } catch {
    imagen.alt = `${imagen.alt} (no se pudo cargar)`;
  }
}

function liberarImagenesEvidencia() {
  estado.evidenceObjectUrls.forEach((url) => URL.revokeObjectURL(url));
  estado.evidenceObjectUrls = [];
}

function camposActividad(meta) {
  const campos = document.createDocumentFragment();
  for (const [name,label,type] of [
    ["name","Nombre de la actividad","text"], ["execution_date","Fecha de ejecución","date"],
    ["item","Ítem de la matriz","select"], ["contact_name","Nombre del contacto","text"],
    ["contact_phone","Teléfono","tel"]
  ]) {
    const field = crearElemento("label","",label);
    const input = crearElemento(type==="select"?"select":"input","in");
    input.name = name;
    if (type==="select") {
      input.append(new Option("Sin ítem (otra gestión)", ""));
      meta.items.forEach(i=>input.append(new Option(i.code+" · "+i.name,i.id)));
    } else input.type = type;
    if (type==="date") input.value=meta.fecha;
    input.required = name==="name" || name==="execution_date";
    field.append(input);
    campos.append(field);
  }
  campos.append(crearElemento("p", "meta", "Completa el contacto y teléfono si el indicador los requiere."));
  return campos;
}

function formularioActividad(detalle) {
  const meta = detalle.alta_actividad;
  const panel = crearElemento("details", "detalle-item");
  panel.append(crearElemento("summary", "btn primary block", "Registrar actividad"));
  const form = crearElemento("form", "alta-actividad");
  const error=crearElemento("p","estado-error");
  error.hidden = true;
  error.setAttribute("role","alert");
  const submit=crearElemento("button","btn primary block","Guardar actividad");
  submit.type="submit";
  form.append(camposActividad(meta), error, submit);
  form.onsubmit=async event=>{
    event.preventDefault();
    if (submit.disabled) return;
    submit.disabled=true;
    error.hidden = true;
    try {
      const {response,data}=await fetchApi("/agenda/tareas/"+meta.task+"/actividades/",{
        method:"POST",body:JSON.stringify(Object.fromEntries(new FormData(form)))
      });
      if(!response?.ok || !data?.ok) throw Error(data?.message || "No se pudo registrar la actividad.");
      await verDetalle(detalle.ruta || detalle.id);
    } catch(e) {
      error.textContent=e.message;
      error.hidden = false;
      submit.disabled=false;
    }
  };
  panel.append(form);
  return panel;
}

function renderDetalle(detalle) {
  liberarImagenesEvidencia();
  estado.detalle = detalle;
  document.getElementById("detalle-titulo").textContent =
    `${detalle.code || "Sin código"} – ${detalle.title || "Sin título"}`;

  const contenedor = document.getElementById("contenido-detalle");
  contenedor.replaceChildren();

  const resumen = crearSeccion("Compromiso");
  resumen.append(
    crearCampo("Estado", detalle.status_label || detalle.status),
    crearCampo("Fecha de compromiso", formatearFecha(detalle.due_date)),
    crearCampo("Responsable", detalle.responsible_name),
    crearCampo("Delegación", detalle.delegation_name),
    crearCampo("Período de origen", detalle.origin_period),
    crearCampo("Prioridad", detalle.vencida ? "Vencida" : detalle.priority ? "Prioritaria" : ""),
    crearCampo("Fecha de solicitud", formatearFecha(detalle.request_date)),
    crearCampo("Solicitante", detalle.requester),
    crearCampo("Territorio", detalle.territory),
    crearCampo("Área de apoyo", detalle.support_area),
    crearCampo("Notas", detalle.notes),
    crearCampo("Número de carta", detalle.letter_number),
    crearCampo("Teléfono de contacto", detalle.contact_phone),
    crearCampo("Organización", detalle.organization),
  );

  if (!detalle.es_tarea && detalle.verification_code) {
    const codigo = crearElemento("div", "codigo-verificacion");
    codigo.append(
      crearElemento("span", "codigo-verificacion-etiqueta", "Código de verificación"),
      crearElemento("strong", "", detalle.verification_code),
    );
    codigo.append(crearElemento(
      "p",
      "codigo-verificacion-ayuda",
      "Incluye este código en la foto de respaldo.",
    ));
    resumen.append(codigo);
  }

  if (detalle.proof_image_url) {
    const imagen = crearImagenEvidencia(detalle.proof_image_url, "Foto de respaldo del compromiso");
    if (imagen) {
      resumen.append(imagen);
    }
  }
  contenedor.append(resumen);

  if (detalle.alta_actividad) contenedor.append(formularioActividad(detalle));
  const acciones = crearElemento("div", "detalle-acciones");
  if (detalle.puede_adjuntar_foto) {
    const botonEvidencia = crearElemento("button", "btn primary block", "Adjuntar fotografía");
    botonEvidencia.type = "button";
    botonEvidencia.addEventListener("click", () => abrirEvidencia(detalle));
    acciones.append(botonEvidencia);
  } else if (detalle.motivo_no_adjuntar_foto) {
    acciones.append(crearElemento("p", "aviso aviso-informativo", detalle.motivo_no_adjuntar_foto));
  }
  if (detalle.puede_cerrar) {
    const botonCerrar = crearElemento("button", "btn primary block", "Cerrar compromiso");
    botonCerrar.type = "button";
    botonCerrar.addEventListener("click", () => abrirCerrar(detalle.id));
    acciones.append(botonCerrar);
  }
  if (acciones.childElementCount) {
    contenedor.append(acciones);
  }

  if (detalle.es_tarea) {
    const aviso = crearElemento("div", "aviso aviso-informativo");
    aviso.textContent =
      "Coordinación cerrará este compromiso desde el portal cuando apruebe todas las actividades.";
    contenedor.append(aviso);
  } else if (!detalle.puede_cerrar && detalle.motivo_no_cerrable) {
    const aviso = crearElemento("div", "aviso aviso-advertencia");
    aviso.textContent = detalle.motivo_no_cerrable || "No se puede cerrar este compromiso.";
    contenedor.append(aviso);
  }

  const actividades = crearSeccion("Actividades");
  if (detalle.actividades?.length) {
    detalle.actividades.forEach((actividad) => {
      const tarjeta = crearElemento("article", "detalle-item");
      tarjeta.append(
        crearElemento("h4", "", actividad.name || "Actividad sin nombre"),
        crearCampo("Código de verificación", actividad.code),
        crearCampo("Estado", actividad.status_label || actividad.status),
        crearCampo("Fecha de ejecución", formatearFecha(actividad.execution_date)),
        crearCampo("Contacto", actividad.contact_name),
        crearCampo("Teléfono", actividad.contact_phone),
      );

      const evidencias = actividad.evidencias || [];
      if (evidencias.length) {
        const titulo = crearElemento("h5", "detalle-subtitulo", "Evidencias");
        tarjeta.append(titulo);
        evidencias.forEach((evidencia) => {
          const item = crearElemento("div", "evidencia-item");
          item.append(
            crearCampo("Revisión", evidencia.review_status_label || evidencia.review_status),
            crearCampo("Fecha de envío", formatearFechaHora(evidencia.created_at)),
          );
          const imagen = crearImagenEvidencia(
            evidencia.file_url,
            `Evidencia ${evidencia.id}`,
          );
          if (imagen) {
            item.append(imagen);
          }
          tarjeta.append(item);
        });
      } else {
        tarjeta.append(crearElemento("p", "detalle-vacio", "Sin evidencias."));
      }
      actividades.append(tarjeta);
    });
  } else {
    actividades.append(crearElemento("p", "detalle-vacio", "Sin actividades."));
  }
  contenedor.append(actividades);

  if (detalle.historial?.length) {
    const historial = crearSeccion("Historial");
    detalle.historial.forEach((cambio) => {
      const item = crearElemento("article", "detalle-item");
      item.append(
        crearElemento("h4", "", cambio.kind_label || cambio.kind || "Cambio"),
        crearCampo("Desde", cambio.from_value),
        crearCampo("Hasta", cambio.to_value),
        crearCampo("Registrado por", cambio.changed_by),
        crearCampo("Fecha", formatearFechaHora(cambio.created_at)),
        crearCampo("Notas", cambio.notes),
      );
      historial.append(item);
    });
    contenedor.append(historial);
  }

  if (detalle.comentarios?.length) {
    const comentarios = crearSeccion("Comentarios");
    detalle.comentarios.forEach((comentario) => {
      const item = crearElemento("article", "detalle-item");
      item.append(
        crearElemento("h4", "", comentario.author || "Usuario"),
        crearElemento("p", "", comentario.text || ""),
        crearElemento("small", "detalle-fecha", formatearFechaHora(comentario.created_at)),
      );
      comentarios.append(item);
    });
    contenedor.append(comentarios);
  }
}

async function verDetalle(id, accion) {
  estado.detalleConsulta?.abort();
  const consulta = new AbortController();
  estado.detalleConsulta = consulta;
  const contenedor = document.getElementById("contenido-detalle");
  contenedor.replaceChildren(crearElemento("p", "estado-carga", "Cargando detalle..."));
  ir("pantalla-detalle");

  try {
    const { response, data } = await fetchApi(`/agenda/${id}/`, { signal: consulta.signal });
    if (consulta.signal.aborted || !estado.token || !document.getElementById("pantalla-detalle").classList.contains("active")) return;
    if (!response.ok || !data?.ok) throw new Error(data?.message || "No fue posible cargar el detalle.");
    renderDetalle(data);
    if (accion === "actividad") {
      const form = contenedor.querySelector(".alta-actividad");
      if (form) {
        form.closest("details").open = true;
        form.scrollIntoView({ block: "start" });
      }
    } else if (accion === "evidencia" && data.puede_adjuntar_foto) {
      abrirEvidencia(data);
    }
  } catch (error) {
    if (!consulta.signal.aborted) contenedor.replaceChildren(crearElemento("p", "estado-error", error.message));
  } finally {
    if (estado.detalleConsulta === consulta) estado.detalleConsulta = null;
  }
}

function cargarCanvasImagen(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const imagen = new Image();
    imagen.onload = () => {
      URL.revokeObjectURL(url);
      resolve(imagen);
    };
    imagen.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("No fue posible leer la imagen seleccionada."));
    };
    imagen.src = url;
  });
}

function canvasToBlob(canvas, quality) {
  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (blob) {
        resolve(blob);
      } else {
        reject(new Error("No fue posible procesar la imagen."));
      }
    }, "image/jpeg", quality);
  });
}

async function comprimirImagen(file) {
  if (file.type && !file.type.startsWith("image/")) {
    throw new Error("Selecciona un archivo de imagen.");
  }

  const imagen = await cargarCanvasImagen(file);
  const canvas = document.createElement("canvas");
  const contexto = canvas.getContext("2d");
  if (!contexto) {
    throw new Error("El dispositivo no puede procesar esta imagen.");
  }

  let escala = 1;
  let calidad = 0.8;
  let blob;

  do {
    const ancho = Math.max(1, Math.round(imagen.naturalWidth * escala));
    const alto = Math.max(1, Math.round(imagen.naturalHeight * escala));
    const ladoMayor = Math.max(ancho, alto);
    const factorLimite = Math.min(1, 1600 / ladoMayor);
    canvas.width = Math.round(ancho * factorLimite);
    canvas.height = Math.round(alto * factorLimite);
    contexto.clearRect(0, 0, canvas.width, canvas.height);
    contexto.drawImage(imagen, 0, 0, canvas.width, canvas.height);
    blob = await canvasToBlob(canvas, calidad);

    if (blob.size <= MAX_UPLOAD_BYTES) {
      return blob;
    }

    calidad -= 0.1;
    if (calidad < 0.1) {
      calidad = 0.8;
      escala *= 0.9;
    }
  } while (escala > 0.05);

  throw new Error("No fue posible reducir la imagen por debajo de 1,8 MB.");
}

async function prepararFotoCierre(file) {
  ocultarErrorCampo("cerrar-foto", "cerrar-foto-err");
  ocultarErrorEnvio("cerrar-global-err");
  if (!file) return;
  const boton = document.getElementById("cerrar-btn-enviar");
  boton.disabled = true;
  mostrarProgreso("cerrar-progreso", "Procesando foto...");
  try {
    const blob = await comprimirImagen(file);
    estado.cerrarArchivo = blob;
    if (estado.cerrarPreviewUrl) URL.revokeObjectURL(estado.cerrarPreviewUrl);
    estado.cerrarPreviewUrl = URL.createObjectURL(blob);
    const imagen = crearElemento("img", "foto-preview");
    imagen.src = estado.cerrarPreviewUrl;
    imagen.alt = "Vista previa de la foto seleccionada";
    document.getElementById("cerrar-preview").replaceChildren(imagen);
    mostrarProgreso("cerrar-progreso", `Foto lista (${Math.ceil(blob.size / 1024)} KB).`);
  } catch (error) {
    ocultarProgreso("cerrar-progreso");
    mostrarErrorCampo("cerrar-foto", "cerrar-foto-err", error.message);
  } finally {
    boton.disabled = false;
  }
}

function liberarEnvioEvidencia() {
  if (estado.envioEvidencia?.preview) URL.revokeObjectURL(estado.envioEvidencia.preview);
  estado.envioEvidencia = null;
}

function claveEnvioEvidencia() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("");
}

function abrirEvidencia(detalle) {
  liberarEnvioEvidencia();
  const contenedor = document.getElementById("contenido-evidencia");
  const flujo = { foto: null, preview: "", intento: null, procesando: false, enviando: false, seleccion: 0 };
  estado.envioEvidencia = flujo;
  const form = crearElemento("form", "evidencia-form");
  const campo = crearElemento("label", "evidencia-campo", "Actividad");
  const select = crearElemento("select", "in");
  select.id = "evidencia-actividad_id";
  for (const actividad of detalle.actividades || []) {
    const nombre = `${actividad.code} · ${actividad.name}`;
    const option = new Option(actividad.admite_evidencia ? nombre : `${nombre} · evidencia en revisión o aprobada`, actividad.id);
    option.disabled = !actividad.admite_evidencia;
    select.append(option);
  }
  if (detalle.alta_actividad) select.append(new Option("Registrar una actividad nueva", "nueva"));
  select.value = Array.from(select.options).find(option => !option.disabled)?.value || "";
  campo.append(select);

  const nueva = crearElemento("fieldset", "alta-actividad evidencia-nueva");
  if (detalle.alta_actividad) {
    nueva.append(crearElemento("legend", "", "Datos de la actividad"), camposActividad(detalle.alta_actividad));
  }

  const botonesFoto = crearElemento("div", "evidencia-fuentes");
  const tomar = crearElemento("button", "btn soft", "Tomar fotografía");
  const elegir = crearElemento("button", "btn soft", "Seleccionar desde galería");
  const camara = crearElemento("input", "");
  const galeria = crearElemento("input", "");
  camara.id = "evidencia-camara";
  galeria.id = "evidencia-galeria";
  camara.setAttribute("capture", "environment");
  for (const [input, boton] of [[camara, tomar], [galeria, elegir]]) {
    input.type = "file";
    input.accept = "image/*";
    input.hidden = true;
    boton.type = "button";
    boton.addEventListener("click", () => {
      input.value = "";
      input.click();
    });
    input.addEventListener("change", () => procesarFoto(input.files[0]));
    botonesFoto.append(boton, input);
  }

  const preview = crearElemento("div", "foto-preview evidencia-preview");
  preview.id = "evidencia-preview";
  const quitar = crearElemento("button", "btn ghost", "Quitar fotografía");
  quitar.type = "button";
  const status = crearElemento("p", "estado-progreso");
  status.setAttribute("role", "status");
  const error = crearElemento("p", "estado-error");
  error.setAttribute("role", "alert");
  error.hidden = true;
  const enviar = crearElemento("button", "btn primary block", "Enviar a revisión");
  enviar.id = "evidencia-btn-enviar";
  enviar.type = "submit";
  const volver = document.getElementById("btn-volver-evidencia");
  volver.disabled = false;
  form.append(campo, nueva, botonesFoto, preview, quitar, status, error, enviar);
  contenedor.replaceChildren(form);

  function actualizarControles() {
    const bloqueado = flujo.enviando || Boolean(flujo.intento);
    select.disabled = bloqueado;
    nueva.hidden = select.value !== "nueva";
    nueva.disabled = bloqueado || nueva.hidden;
    tomar.disabled = elegir.disabled = bloqueado;
    quitar.hidden = !flujo.foto && !flujo.procesando;
    quitar.disabled = bloqueado;
    enviar.disabled = flujo.enviando || flujo.procesando || !flujo.foto || !select.value;
    enviar.textContent = flujo.enviando ? "Enviando…" : flujo.intento ? "Reintentar envío" : "Enviar a revisión";
    volver.disabled = flujo.enviando;
  }

  function limpiarFoto() {
    flujo.seleccion += 1;
    flujo.procesando = false;
    flujo.foto = null;
    if (flujo.preview) URL.revokeObjectURL(flujo.preview);
    flujo.preview = "";
    preview.replaceChildren();
    status.hidden = true;
    error.hidden = true;
  }

  async function procesarFoto(archivo) {
    if (!archivo || flujo.intento) return;
    limpiarFoto();
    const seleccion = flujo.seleccion;
    flujo.procesando = true;
    status.textContent = "Procesando fotografía…";
    status.hidden = false;
    actualizarControles();
    try {
      const foto = await comprimirImagen(archivo);
      if (flujo.seleccion !== seleccion || estado.envioEvidencia !== flujo) return;
      flujo.foto = foto;
      flujo.preview = URL.createObjectURL(foto);
      const imagen = crearElemento("img", "foto-preview");
      imagen.src = flujo.preview;
      imagen.alt = "Vista previa de la fotografía para revisión";
      preview.replaceChildren(imagen);
      status.textContent = `Fotografía lista (${Math.ceil(foto.size / 1024)} KB). Puedes quitarla o elegir otra.`;
    } catch (e) {
      if (flujo.seleccion !== seleccion || estado.envioEvidencia !== flujo) return;
      status.hidden = true;
      error.textContent = `${e.message} Prueba con una imagen JPEG o PNG.`;
      error.hidden = false;
    } finally {
      if (flujo.seleccion === seleccion && estado.envioEvidencia === flujo) {
        flujo.procesando = false;
        actualizarControles();
      }
    }
  }

  quitar.addEventListener("click", () => {
    limpiarFoto();
    actualizarControles();
  });
  select.addEventListener("change", actualizarControles);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (flujo.enviando || flujo.procesando || !flujo.foto || !select.value) return;
    if (!flujo.intento) {
      const fields = Object.fromEntries(new FormData(form));
      const payload = new FormData();
      payload.append("foto", flujo.foto, "evidencia.jpg");
      payload.append("envio_id", claveEnvioEvidencia());
      if (select.value === "nueva") payload.append("actividad_nueva", JSON.stringify(fields));
      else payload.append("actividad_id", select.value);
      flujo.intento = payload;
    }

    flujo.enviando = true;
    error.hidden = true;
    status.hidden = false;
    status.textContent = "Enviando fotografía a revisión…";
    actualizarControles();
    try {
      const id = detalle.ruta || detalle.id;
      const { response, data } = await fetchApi(
        `/agenda/${id}/evidencia/`, { method: "POST", body: flujo.intento }, false,
      );
      if (estado.envioEvidencia !== flujo) return;
      if (!response.ok || !data?.ok) {
        if (response.status >= 500 || !data) throw new Error("No se pudo confirmar el envío. Reintenta con esta misma fotografía.");
        flujo.intento = null;
        const fotoError = data.errors?.foto;
        throw new Error(fotoError ? textoErrorCampo(fotoError) : data.message || "No fue posible enviar la fotografía.");
      }
      mostrarToast(data.message || "Fotografía enviada a revisión.");
      ir("pantalla-lista");
      await cargarCompromisos(true);
    } catch (e) {
      if (estado.envioEvidencia !== flujo) return;
      status.hidden = true;
      error.textContent = e instanceof TypeError ? "Se interrumpió la conexión. La fotografía se conservó; puedes reintentar." : e.message;
      error.hidden = false;
    } finally {
      flujo.enviando = false;
      if (estado.envioEvidencia === flujo) actualizarControles();
    }
  });
  actualizarControles();
  ir("pantalla-evidencia");
}
function abrirCerrar(entryId) {
  estado.cerrarEntryId = entryId;
  estado.cerrarArchivo = null;
  const contenedor = document.getElementById("contenido-cerrar");
  contenedor.replaceChildren();
  contenedor.append(crearElemento("h2", "pantalla-titulo", "Cerrar compromiso"));

  const campoCodigo = crearElemento("div", "field");
  campoCodigo.append(crearElemento("label", "fl", "Código de verificación"));
  const codigo = document.createElement("input");
  codigo.id = "cerrar-codigo";
  codigo.className = "in";
  codigo.type = "text";
  codigo.maxLength = 6;
  codigo.autocomplete = "off";
  codigo.autocapitalize = "characters";
  const errorCodigo = crearElemento("div", "err");
  errorCodigo.id = "cerrar-codigo-err";
  errorCodigo.hidden = true;
  campoCodigo.append(codigo, errorCodigo);

  const campoFoto = crearElemento("div", "field");
  campoFoto.append(crearElemento("label", "fl", "Foto de respaldo"));
  const foto = document.createElement("input");
  foto.id = "cerrar-foto";
  foto.type = "file";
  foto.accept = "image/jpeg,image/png";
  foto.capture = "environment";
  foto.className = "in";
  const preview = crearElemento("div", "foto-preview");
  preview.id = "cerrar-preview";
  const errorFoto = crearElemento("div", "err");
  errorFoto.id = "cerrar-foto-err";
  errorFoto.hidden = true;
  campoFoto.append(foto, preview, errorFoto);

  const progreso = crearElemento("div", "estado-progreso");
  progreso.id = "cerrar-progreso";
  progreso.hidden = true;
  const errorGlobal = crearElemento("div", "err-global");
  errorGlobal.id = "cerrar-global-err";
  errorGlobal.hidden = true;
  const boton = crearElemento("button", "btn primary block", "Cerrar compromiso");
  boton.id = "cerrar-btn-enviar";
  boton.type = "button";

  contenedor.append(campoCodigo, campoFoto, progreso, errorGlobal, boton);
  foto.addEventListener("change", () => prepararFotoCierre(foto.files[0]));
  boton.addEventListener("click", enviarCierre);
  ir("pantalla-cerrar");
}

async function enviarCierre() {
  const boton = document.getElementById("cerrar-btn-enviar");
  const codigo = document.getElementById("cerrar-codigo").value.trim().toUpperCase();
  ocultarErrorCampo("cerrar-codigo", "cerrar-codigo-err");
  ocultarErrorCampo("cerrar-foto", "cerrar-foto-err");
  ocultarErrorEnvio("cerrar-global-err");

  if (!codigo) {
    mostrarErrorCampo(
      "cerrar-codigo",
      "cerrar-codigo-err",
      "Ingresa el código de verificación.",
    );
    return;
  }
  if (!estado.cerrarArchivo) {
    mostrarErrorCampo(
      "cerrar-foto",
      "cerrar-foto-err",
      "Selecciona una foto.",
    );
    return;
  }

  boton.disabled = true;
  mostrarProgreso("cerrar-progreso", "Cerrando compromiso...");

  try {
    const formData = new FormData();
    formData.append("codigo", codigo);
    formData.append("foto", estado.cerrarArchivo, "cierre.jpg");
    const { response, data } = await fetchApi(
      `/compromisos/${estado.cerrarEntryId}/cerrar/`,
      { method: "POST", body: formData },
      false,
    );
    if (!response || !data) {
      return;
    }
    if (!response.ok || !data.ok) {
      if (data.errors) {
        pintarErrores(data.errors, "cerrar");
      }
      throw new Error(data.message || "No fue posible cerrar el compromiso.");
    }

    mostrarToast(data.message || "Compromiso cerrado.");
    estado.cerrarArchivo = null;
    ir("pantalla-lista");
    await cargarCompromisos(true);
  } catch (error) {
    if (error instanceof TypeError) {
      mostrarErrorEnvio(
        "cerrar-global-err",
        "Error de red. La foto se conservó.",
        enviarCierre,
      );
    } else {
      mostrarErrorGlobal("cerrar-global-err", error.message);
    }
  } finally {
    boton.disabled = false;
    ocultarProgreso("cerrar-progreso");
  }
}

async function cargarPerfil() {
  const contenedor = document.getElementById("contenido-perfil");
  contenedor.replaceChildren(crearElemento("p", "estado-carga", "Cargando perfil..."));
  ir("pantalla-perfil");

  try {
    const { response, data } = await fetchApi("/auth/user/");
    if (!data && estado.token) throw new Error("Respuesta de sesión no disponible.");
    if (!estado.token) return;
    if (!response.ok || !data?.ok) {
      throw new Error(data.message || "No fue posible cargar el perfil.");
    }

    const usuario = data.user;
    contenedor.replaceChildren();
    const tarjeta = crearElemento("section", "perfil-card");
    tarjeta.append(
      crearElemento("h2", "pantalla-titulo", "Perfil"),
      crearCampo("Usuario", usuario.username),
      crearCampo("Correo", usuario.email),
      crearCampo("Nombre", usuario.full_name),
      crearCampo("RUT", usuario.rut),
      crearCampo("Rol", usuario.role),
      crearCampo("Alcance", usuario.scope),
    );
    const boton = crearElemento("button", "btn danger block", "Cerrar sesión");
    boton.type = "button";
    boton.addEventListener("click", cerrarSesion);
    tarjeta.append(boton);
    contenedor.append(tarjeta);
  } catch (error) {
    contenedor.replaceChildren(crearElemento("p", "estado-error", error.message));
  }
}

async function cargarAvisos() {
  ir("pantalla-avisos");
  const contenedor = document.getElementById("contenido-avisos");
  contenedor.replaceChildren(crearElemento("p", "estado-carga", "Cargando avisos…"));
  try {
    const { response, data } = await fetchApi("/avisos/");
    if (!estado.token) return;
    if (!response.ok || !data?.ok) throw new Error(data?.message || "No fue posible cargar los avisos.");
    const avisos = data.results.map(aviso => {
      const tarjeta = crearElemento("article", "perfil-card aviso-tarjeta");
      tarjeta.append(crearElemento("h2", "pantalla-titulo", aviso.title),
        crearElemento("p", "", aviso.text),
        crearElemento("time", "detalle-fecha", formatearFechaHora(aviso.created_at)));
      return tarjeta;
    });
    contenedor.replaceChildren(...(avisos.length ? avisos : [crearElemento("p", "estado-vacio", "No tienes avisos.")]));
  } catch (error) {
    contenedor.replaceChildren(crearElemento("p", "estado-error", error.message));
  }
}

function volverAgenda() {
  ir("pantalla-lista");
  cargarCompromisos(true);
}

async function inicializarSesion() {
  if (!estado.token) {
    ir("pantalla-login");
    return;
  }

  try {
    const { response, data } = await fetchApi("/auth/user/");
    if (!response || !data) {
      return;
    }
    if (!response.ok || !data.ok) {
      limpiarSesion();
      ir("pantalla-login");
      return;
    }

    estado.user = data.user;
    actualizarUsuario();
    if (data.debe_cambiar_clave) {
      ir("pantalla-cambiar-clave");
      return;
    }

    ir("pantalla-lista");
    await cargarCompromisos(true);
  } catch {
    limpiarSesion();
    ir("pantalla-login");
    mostrarToast("No fue posible validar la sesión.");
  }
}

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("form-login").addEventListener("submit", handleLogin);
  document.getElementById("form-cambiar-clave").addEventListener("submit", handleCambiarClave);

  document.getElementById("login-toggle-pw").addEventListener("click", () => {
    const input = document.getElementById("login-password");
    const boton = document.getElementById("login-toggle-pw");
    const mostrar = input.type === "password";
    input.type = mostrar ? "text" : "password";
    boton.textContent = mostrar ? "Ocultar" : "Mostrar";
  });

  document.getElementById("filtro-estado").addEventListener("change", () => {
    sincronizarChips();
    cargarCompromisos(true);
  });
  document.querySelectorAll(".agenda-chips button").forEach(boton => {
    boton.addEventListener("click", () => {
      document.getElementById("filtro-estado").value = boton.dataset.estado;
      sincronizarChips();
      cargarCompromisos(true);
    });
  });
  const opciones = document.getElementById("filtros-adicionales");
  document.getElementById("btn-filtros").addEventListener("click", event => {
    opciones.hidden = !opciones.hidden;
    event.currentTarget.setAttribute("aria-expanded", String(!opciones.hidden));
  });
  document.getElementById("filtro-periodo").addEventListener("change", event => {
    estado.periodo = event.currentTarget.value;
    actualizarResumen();
    cargarCompromisos(true);
  });
  document.getElementById("filtro-vencidos").addEventListener("change", () => {
    cargarCompromisos(true);
  });
  document.getElementById("input-busca").addEventListener("input", () => {
    window.clearTimeout(window._buscaTimer);
    window._buscaTimer = window.setTimeout(() => {
      cargarCompromisos(true);
    }, 300);
  });
  document.getElementById("btn-cargar-mas").addEventListener("click", () => {
    cargarCompromisos(false);
  });

  document.getElementById("btn-perfil").addEventListener("click", cargarPerfil);
  document.getElementById("nav-perfil").addEventListener("click", cargarPerfil);
  document.getElementById("btn-avisos").addEventListener("click", cargarAvisos);
  document.getElementById("nav-avisos").addEventListener("click", cargarAvisos);
  document.getElementById("nav-agenda").addEventListener("click", volverAgenda);
  document.getElementById("btn-volver-avisos").addEventListener("click", volverAgenda);
  document.getElementById("btn-volver-lista").addEventListener("click", volverAgenda);
  document.getElementById("btn-volver-evidencia").addEventListener("click", () => {
    ir("pantalla-detalle");
  });
  document.getElementById("btn-volver-cerrar").addEventListener("click", () => {
    ir("pantalla-detalle");
  });
  document.getElementById("btn-volver-perfil").addEventListener("click", volverAgenda);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && document.getElementById("pantalla-lista").classList.contains("active")) {
      cargarCompromisos(true);
    }
  });

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/movil/sw.js", { scope: "/movil/", updateViaCache: "none" })
      .catch(() => { /* La navegación directa funciona sin service worker. */ });
  }

  inicializarSesion();
});
