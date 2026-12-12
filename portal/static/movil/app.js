/* ==================== SGR Móvil – etapa inicial ==================== */

const API_BASE = "/api/v1";
const TOKEN_KEY = "sgr_movil_token";
const PAGE_SIZE = 20;
const MAX_UPLOAD_BYTES = 1.8 * 1024 * 1024;

const estado = {
  token: localStorage.getItem(TOKEN_KEY),
  user: null,
  compromisos: [],
  offset: 0,
  hasMore: false,
  cargando: false,
  detalle: null,
  evidenciaEntryId: null,
  evidenciaArchivo: null,
  evidenciaPreviewUrl: null,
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
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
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
    && ["token_invalido", "no_autenticado"].includes(data?.code)
  ) {
    limpiarSesion();
    ir("pantalla-login");
    return { response, data: null };
  }

  return { response, data };
}

function ir(idPantalla) {
  document.querySelectorAll(".pantalla").forEach((pantalla) => {
    pantalla.classList.toggle("active", pantalla.id === idPantalla);
  });
  cerrarMenu();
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
  const nombre = crearElemento("strong", "", `${etiqueta}:`);
  fila.append(nombre, document.createTextNode(` ${valor ?? "—"}`));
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
  liberarImagenesEvidencia();
  estado.token = null;
  estado.user = null;
  estado.compromisos = [];
  estado.offset = 0;
  estado.hasMore = false;
  localStorage.removeItem(TOKEN_KEY);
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
  const rol = estado.user?.role || "";
  document.getElementById("drawer-usuario").textContent =
    [nombre, rol].filter(Boolean).join(" · ");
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

    if (!response || !data) {
      return;
    }

    if (response.ok && data.ok) {
      estado.token = data.token;
      estado.user = data.user;
      localStorage.setItem(TOKEN_KEY, estado.token);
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
        localStorage.setItem(TOKEN_KEY, estado.token);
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
  if (estado.cargando) {
    return;
  }

  if (reset) {
    estado.compromisos = [];
    estado.offset = 0;
    estado.hasMore = false;
    document.getElementById("lista-compromisos").replaceChildren();
  }

  estado.cargando = true;
  const botonCargarMas = document.getElementById("btn-cargar-mas");
  botonCargarMas.disabled = true;
  botonCargarMas.textContent = "Cargando...";

  try {
    const params = parametrosLista(estado.offset);
    const { response, data } = await fetchApi(`/compromisos/?${params}`);
    if (!response || !data) {
      return;
    }

    if (!response.ok || !data.ok) {
      throw new Error(data.message || "No fue posible cargar los compromisos.");
    }

    const resultados = Array.isArray(data.results) ? data.results : [];
    estado.compromisos.push(...resultados);
    estado.offset = Number(data.offset || 0) + resultados.length;
    estado.hasMore = Boolean(data.has_more);
    renderCompromisos();
    await actualizarResumen();
  } catch (error) {
    mostrarToast(error.message);
  } finally {
    estado.cargando = false;
    botonCargarMas.disabled = false;
    botonCargarMas.textContent = "Cargar más";
    botonCargarMas.hidden = !estado.hasMore;
  }
}

async function actualizarResumen() {
  let offset = 0;
  let total = 0;
  let abiertos = 0;
  let vencidos = 0;
  let porVencer = 0;

  do {
    const params = parametrosLista(offset, 100);
    const { response, data } = await fetchApi(`/compromisos/?${params}`);
    if (!response || !data || !response.ok || !data.ok) {
      throw new Error(data?.message || "No fue posible cargar el resumen.");
    }

    const resultados = Array.isArray(data.results) ? data.results : [];
    total = Number(data.total || 0);
    for (const compromiso of resultados) {
      if (compromiso.status !== "done" && compromiso.status !== "not_applicable") {
        abiertos += 1;
      }
      if (compromiso.vencida) {
        vencidos += 1;
      } else if (compromiso.proxima_a_vencer) {
        porVencer += 1;
      }
    }
    offset += resultados.length;
  } while (offset < total && offset > 0);

  document.getElementById("resumen-abiertos").textContent = String(abiertos);
  document.getElementById("resumen-vencidos").textContent = String(vencidos);
  document.getElementById("resumen-por-vencer").textContent = String(porVencer);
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

function renderCompromisos() {
  const lista = document.getElementById("lista-compromisos");
  const fragmento = document.createDocumentFragment();

  for (const compromiso of estado.compromisos) {
    const tarjeta = document.createElement("button");
    tarjeta.className = "tarjeta-compromiso";
    tarjeta.type = "button";
    tarjeta.addEventListener("click", () => verDetalle(compromiso.id));

    const codigo = document.createElement("div");
    codigo.className = "codigo";
    codigo.textContent = compromiso.code || "Sin código";

    const titulo = document.createElement("div");
    titulo.className = "titulo";
    titulo.textContent = compromiso.title || "Sin título";

    const meta = document.createElement("div");
    meta.className = "meta";
    meta.append(crearEtiquetaEstado(compromiso));

    const fecha = document.createElement("span");
    fecha.textContent = `Compromiso: ${formatearFecha(compromiso.due_date)}`;
    meta.append(fecha);

    const responsable = document.createElement("span");
    responsable.textContent = `Responsable: ${compromiso.responsible_name || "Sin asignar"}`;
    meta.append(responsable);

    const marcas = document.createElement("div");
    marcas.className = "marcas";
    if (compromiso.vencida) {
      marcas.append(crearMarca("Vencido", "marca-vencido"));
    }
    if (compromiso.proxima_a_vencer) {
      marcas.append(crearMarca("Por vencer", "marca-por-vencer"));
    }

    tarjeta.append(codigo, titulo, meta, marcas);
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

function renderDetalle(detalle) {
  liberarImagenesEvidencia();
  estado.detalle = detalle;
  document.getElementById("detalle-titulo").textContent =
    `${detalle.code || "Sin código"} – ${detalle.title || "Sin título"}`;

  const contenedor = document.getElementById("contenido-detalle");
  contenedor.replaceChildren();

  const resumen = crearSeccion("Datos del compromiso");
  resumen.append(
    crearCampo("ID", detalle.id),
    crearCampo("Código", detalle.code),
    crearCampo("Título", detalle.title),
    crearCampo("Estado", detalle.status_label || detalle.status),
    crearCampo("Fecha de solicitud", formatearFecha(detalle.request_date)),
    crearCampo("Fecha de compromiso", formatearFecha(detalle.due_date)),
    crearCampo("Creado", formatearFechaHora(detalle.created_at)),
    crearCampo("Actualizado", formatearFechaHora(detalle.updated_at)),
    crearCampo("Realizado", formatearFechaHora(detalle.completed_at)),
    crearCampo("Responsable", detalle.responsible_name),
    crearCampo("Delegación", detalle.delegation_name),
    crearCampo("Canal", detalle.channel),
    crearCampo("Solicitante", detalle.requester),
    crearCampo("Territorio", detalle.territory),
    crearCampo("Área de apoyo", detalle.support_area),
    crearCampo("Notas", detalle.notes),
    crearCampo("Número de carta", detalle.letter_number),
    crearCampo("Teléfono de contacto", detalle.contact_phone),
    crearCampo("Organización", detalle.organization),
    crearCampo("Vencido", detalle.vencida ? "Sí" : "No"),
    crearCampo("Por vencer", detalle.proxima_a_vencer ? "Sí" : "No"),
    crearCampo("Es tarea", detalle.es_tarea ? "Sí" : "No"),
  );

  const codigo = crearElemento("div", "codigo-verificacion");
  codigo.append(
    crearElemento("span", "codigo-verificacion-etiqueta", "Código de verificación"),
    crearElemento("strong", "", detalle.verification_code || "Sin código"),
  );
  const advertencia = crearElemento(
    "p",
    "codigo-verificacion-ayuda",
    "Escribe este código en un papel y fotografíalo junto al trabajo.",
  );
  resumen.append(codigo, advertencia);

  if (detalle.proof_image_url) {
    const imagen = crearImagenEvidencia(detalle.proof_image_url, "Foto de respaldo del compromiso");
    if (imagen) {
      resumen.append(imagen);
    }
  }
  contenedor.append(resumen);

  if (detalle.es_tarea) {
    const aviso = crearElemento("div", "aviso aviso-informativo");
    aviso.textContent =
      "Este compromiso pertenece a una tarea. Se cierra con la aprobación final de actividades.";
    contenedor.append(aviso);
  }

  if (!detalle.puede_cerrar) {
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
        crearCampo("Código", actividad.code),
        crearCampo("Estado", actividad.status),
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
            crearCampo("Estado de revisión", evidencia.review_status),
            crearCampo("Validada", evidencia.is_validated ? "Sí" : "No"),
            crearCampo("Subida", formatearFechaHora(evidencia.created_at)),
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

  const historial = crearSeccion("Historial");
  if (detalle.historial?.length) {
    detalle.historial.forEach((cambio) => {
      const item = crearElemento("article", "detalle-item");
      item.append(
        crearElemento("h4", "", cambio.kind_label || cambio.kind || "Cambio"),
        crearCampo("Desde", cambio.from_value),
        crearCampo("Hasta", cambio.to_value),
        crearCampo("Responsable", cambio.changed_by),
        crearCampo("Fecha", formatearFechaHora(cambio.created_at)),
        crearCampo("Notas", cambio.notes),
      );
      historial.append(item);
    });
  } else {
    historial.append(crearElemento("p", "detalle-vacio", "Sin historial."));
  }
  contenedor.append(historial);

  const comentarios = crearSeccion("Comentarios");
  if (detalle.comentarios?.length) {
    detalle.comentarios.forEach((comentario) => {
      const item = crearElemento("article", "detalle-item");
      item.append(
        crearElemento("h4", "", comentario.author || "Usuario"),
        crearElemento("p", "", comentario.text || ""),
        crearElemento("small", "detalle-fecha", formatearFechaHora(comentario.created_at)),
      );
      comentarios.append(item);
    });
  } else {
    comentarios.append(crearElemento("p", "detalle-vacio", "Sin comentarios."));
  }
  contenedor.append(comentarios);

  const acciones = crearElemento("div", "detalle-acciones");
  if (detalle.es_tarea) {
    const botonEvidencia = crearElemento("button", "btn primary block", "Subir evidencia");
    botonEvidencia.type = "button";
    botonEvidencia.addEventListener("click", () => abrirEvidencia(detalle.id));
    acciones.append(botonEvidencia);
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
}

async function verDetalle(id) {
  const contenedor = document.getElementById("contenido-detalle");
  contenedor.replaceChildren(crearElemento("p", "estado-carga", "Cargando detalle..."));
  ir("pantalla-detalle");

  try {
    const { response, data } = await fetchApi(`/compromisos/${id}/`);
    if (!response || !data) {
      return;
    }
    if (!response.ok || !data.ok) {
      throw new Error(data.message || "No fue posible cargar el detalle.");
    }
    renderDetalle(data);
  } catch (error) {
    contenedor.replaceChildren(crearElemento("p", "estado-error", error.message));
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
  if (!["image/jpeg", "image/png"].includes(file.type)) {
    throw new Error("Solo se permiten imágenes JPEG o PNG.");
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

function actualizarPreview(tipo, blob) {
  const preview = document.getElementById(`${tipo}-preview`);
  const urlAnterior = tipo === "evidencia"
    ? estado.evidenciaPreviewUrl
    : estado.cerrarPreviewUrl;
  if (urlAnterior) {
    URL.revokeObjectURL(urlAnterior);
  }

  const url = URL.createObjectURL(blob);
  if (tipo === "evidencia") {
    estado.evidenciaPreviewUrl = url;
  } else {
    estado.cerrarPreviewUrl = url;
  }

  const imagen = document.createElement("img");
  imagen.className = "foto-preview";
  imagen.src = url;
  imagen.alt = "Vista previa de la foto seleccionada";
  preview.replaceChildren(imagen);
}

async function prepararFoto(tipo, file) {
  const inputId = `${tipo}-foto`;
  const errorId = `${tipo}-foto-err`;
  const progresoId = `${tipo}-progreso`;
  const botonId = `${tipo}-btn-enviar`;

  ocultarErrorCampo(inputId, errorId);
  ocultarErrorEnvio(`${tipo}-global-err`);
  if (!file) {
    return;
  }

  const boton = document.getElementById(botonId);
  boton.disabled = true;
  mostrarProgreso(progresoId, "Procesando foto...");

  try {
    const blob = await comprimirImagen(file);
    if (tipo === "evidencia") {
      estado.evidenciaArchivo = blob;
    } else {
      estado.cerrarArchivo = blob;
    }
    actualizarPreview(tipo, blob);
    mostrarProgreso(
      progresoId,
      `Foto lista (${Math.ceil(blob.size / 1024)} KB).`,
    );
  } catch (error) {
    mostrarErrorCampo(inputId, errorId, error.message);
  } finally {
    boton.disabled = false;
  }
}

async function abrirEvidencia(entryId) {
  estado.evidenciaEntryId = entryId;
  estado.evidenciaArchivo = null;
  const contenedor = document.getElementById("contenido-evidencia");
  contenedor.replaceChildren(crearElemento("p", "estado-carga", "Cargando actividades..."));
  ir("pantalla-evidencia");

  try {
    const { response, data } = await fetchApi(`/compromisos/${entryId}/`);
    if (!response || !data) {
      return;
    }
    if (!response.ok || !data.ok) {
      throw new Error(data.message || "No fue posible cargar las actividades.");
    }

    const actividades = data.actividades || [];
    contenedor.replaceChildren();
    contenedor.append(crearElemento("h2", "pantalla-titulo", "Subir evidencia"));

    const campoActividad = crearElemento("div", "field");
    campoActividad.append(crearElemento("label", "fl", "Actividad"));
    const select = document.createElement("select");
    select.id = "evidencia-actividad_id";
    select.className = "in";
    if (!actividades.length) {
      select.disabled = true;
      select.append(new Option("No hay actividades", ""));
    } else {
      actividades.forEach((actividad) => {
        select.append(new Option(actividad.name, String(actividad.id)));
      });
    }
    const errorActividad = crearElemento("div", "err");
    errorActividad.id = "evidencia-actividad_id-err";
    errorActividad.hidden = true;
    campoActividad.append(select, errorActividad);
    contenedor.append(campoActividad);

    const campoFoto = crearElemento("div", "field");
    campoFoto.append(crearElemento("label", "fl", "Foto"));
    const inputFoto = document.createElement("input");
    inputFoto.id = "evidencia-foto";
    inputFoto.type = "file";
    inputFoto.accept = "image/jpeg,image/png";
    inputFoto.capture = "environment";
    inputFoto.className = "in";
    const errorFoto = crearElemento("div", "err");
    errorFoto.id = "evidencia-foto-err";
    errorFoto.hidden = true;
    const preview = crearElemento("div", "foto-preview");
    preview.id = "evidencia-preview";
    campoFoto.replaceChildren(
      campoFoto.firstChild,
      inputFoto,
      preview,
      errorFoto,
    );
    contenedor.append(campoFoto);

    const progreso = crearElemento("div", "estado-progreso");
    progreso.id = "evidencia-progreso";
    progreso.hidden = true;
    const errorGlobal = crearElemento("div", "err-global");
    errorGlobal.id = "evidencia-global-err";
    errorGlobal.hidden = true;
    const boton = crearElemento("button", "btn primary block", "Subir evidencia");
    boton.id = "evidencia-btn-enviar";
    boton.type = "button";
    boton.disabled = !actividades.length;
    contenedor.append(progreso, errorGlobal, boton);

    inputFoto.addEventListener("change", () => {
      prepararFoto("evidencia", inputFoto.files[0]);
    });
    boton.addEventListener("click", enviarEvidencia);
  } catch (error) {
    contenedor.replaceChildren(crearElemento("p", "estado-error", error.message));
  }
}

async function enviarEvidencia() {
  const boton = document.getElementById("evidencia-btn-enviar");
  const actividadId = document.getElementById("evidencia-actividad_id").value;
  ocultarErrorCampo("evidencia-actividad_id", "evidencia-actividad_id-err");
  ocultarErrorCampo("evidencia-foto", "evidencia-foto-err");
  ocultarErrorEnvio("evidencia-global-err");

  if (!actividadId) {
    mostrarErrorCampo(
      "evidencia-actividad_id",
      "evidencia-actividad_id-err",
      "Selecciona una actividad.",
    );
    return;
  }
  if (!estado.evidenciaArchivo) {
    mostrarErrorCampo(
      "evidencia-foto",
      "evidencia-foto-err",
      "Selecciona una foto.",
    );
    return;
  }

  boton.disabled = true;
  mostrarProgreso("evidencia-progreso", "Subiendo evidencia...");

  try {
    const formData = new FormData();
    formData.append("foto", estado.evidenciaArchivo, "evidencia.jpg");
    formData.append("actividad_id", actividadId);
    const { response, data } = await fetchApi(
      `/compromisos/${estado.evidenciaEntryId}/evidencia/`,
      { method: "POST", body: formData },
      false,
    );
    if (!response || !data) {
      return;
    }
    if (!response.ok || !data.ok) {
      if (data.errors) {
        pintarErrores(data.errors, "evidencia");
      }
      throw new Error(data.message || "No fue posible subir la evidencia.");
    }

    mostrarToast(data.message || "Evidencia subida.");
    estado.evidenciaArchivo = null;
    ir("pantalla-lista");
    await cargarCompromisos(true);
  } catch (error) {
    if (error instanceof TypeError) {
      mostrarErrorEnvio(
        "evidencia-global-err",
        "Error de red. La foto se conservó.",
        enviarEvidencia,
      );
    } else {
      mostrarErrorGlobal("evidencia-global-err", error.message);
    }
  } finally {
    boton.disabled = false;
    ocultarProgreso("evidencia-progreso");
  }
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
  foto.addEventListener("change", () => prepararFoto("cerrar", foto.files[0]));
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
    if (!response || !data) {
      return;
    }
    if (!response.ok || !data.ok) {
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

function cerrarMenu() {
  document.getElementById("drawer-menu").classList.remove("open");
  document.getElementById("overlay-menu").hidden = true;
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

  document.getElementById("btn-menu").addEventListener("click", () => {
    const drawer = document.getElementById("drawer-menu");
    const abierto = drawer.classList.toggle("open");
    document.getElementById("overlay-menu").hidden = !abierto;
  });
  document.getElementById("overlay-menu").addEventListener("click", cerrarMenu);
  document.getElementById("btn-perfil").addEventListener("click", cargarPerfil);
  document.getElementById("drawer-perfil").addEventListener("click", (event) => {
    event.preventDefault();
    cargarPerfil();
  });
  document.getElementById("btn-cerrar-sesion").addEventListener("click", cerrarSesion);
  document.getElementById("drawer-cerrar-sesion").addEventListener("click", (event) => {
    event.preventDefault();
    cerrarSesion();
  });
  document.getElementById("btn-volver-lista").addEventListener("click", () => {
    ir("pantalla-lista");
  });
  document.getElementById("btn-volver-evidencia").addEventListener("click", () => {
    ir("pantalla-detalle");
  });
  document.getElementById("btn-volver-cerrar").addEventListener("click", () => {
    ir("pantalla-detalle");
  });
  document.getElementById("btn-volver-perfil").addEventListener("click", () => {
    ir("pantalla-lista");
  });

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/movil/sw.js", { scope: "/movil/" }).catch(() => {
      mostrarToast("No fue posible activar el acceso rápido.");
    });
  }

  inicializarSesion();
});
