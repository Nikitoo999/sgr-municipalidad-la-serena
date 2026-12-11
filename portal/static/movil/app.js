/* ==================== SGR Móvil – App JS (ES modules) ==================== */

const API_BASE = "/api/v1";
const TOKEN_KEY = "sgr_movil_token";

let estado = {
  token: null,
  user: null,
  compromisos: [],
  offset: 0,
  limit: 20,
  hasMore: true,
  cargando: false,
  detalleId: null,
  evidenciaEntryId: null,
  cerrarEntryId: null,
};

function apiHeaders() {
  const h = { "Content-Type": "application/json" };
  if (estado.token) {
    h["Authorization"] = "Bearer " + estado.token;
  }
  return h;
}

function mostrarToast(texto) {
  const toast = document.getElementById("toast");
  toast.textContent = texto;
  toast.classList.add("mostrar");
  setTimeout(() => toast.classList.remove("mostrar"), 3000);
}

function mostrarErrorGlobal(id, texto) {
  const el = document.getElementById(id);
  if (el) { el.textContent = texto; el.style.display = "block"; }
}

function ocultarErrorGlobal(id) {
  const el = document.getElementById(id);
  if (el) el.style.display = "none";
}

function mostrarErrorCampo(idCampo, idErr, texto) {
  const inp = document.getElementById(idCampo);
  const err = document.getElementById(idErr);
  if (inp) inp.setAttribute("aria-invalid", "true");
  if (err) { err.textContent = texto; err.style.display = "block"; }
}

function ocultarErrorCampo(idCampo, idErr) {
  const inp = document.getElementById(idCampo);
  const err = document.getElementById(idErr);
  if (inp) inp.removeAttribute("aria-invalid");
  if (err) { err.textContent = ""; err.style.display = "none"; }
}

function ir(idPantalla) {
  document.querySelectorAll(".pantalla").forEach((p) => p.classList.remove("active"));
  document.getElementById(idPantalla).classList.add("active");
  const drawer = document.getElementById("drawer-menu");
  if (drawer) drawer.classList.remove("open");
  const overlay = document.getElementById("overlay-menu");
  if (overlay) overlay.style.display = "none";
}

async function fetchApi(path, opts = {}) {
  const headers = { ...apiHeaders(), ...opts.headers };
  const res = await fetch(API_BASE + path, { ...opts, headers });
  let data = null;
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    data = await res.json();
  }
  if (res.status === 401) {
    logout();
    return null;
  }
  return { res, data };
}

// ============================================================
// Autenticación
// ============================================================

async function handleLogin(e) {
  e.preventDefault();
  const btn = document.getElementById("login-btn");
  const usuario = document.getElementById("login-username").value.trim();
  const clave = document.getElementById("login-password").value;

  ocultarErrorGlobal("login-global-err");
  ocultarErrorCampo("login-username", "login-username-err");
  ocultarErrorCampo("login-password", "login-password-err");

  btn.disabled = true;
  btn.textContent = "Ingresando...";

  try {
    const { res, data } = await fetchApi("/auth/login/", {
      method: "POST",
      body: JSON.stringify({ username: usuario, password: clave }),
    });
    if (!res) return;
    if (res.ok && data.ok) {
      estado.token = data.token;
      estado.user = data.user;
      localStorage.setItem(TOKEN_KEY, estado.token);
      document.getElementById("drawer-usuario").textContent =
        (estado.user.full_name || "") + " · " + (estado.user.role || "");
      if (data.debe_cambiar_clave) {
        ir("pantalla-cambiar-clave");
      } else {
        ir("pantalla-lista");
        cargarCompromisos();
      }
    } else {
      if (data.code === "credenciales_invalidas") {
        mostrarErrorGlobal("login-global-err", data.message || "Usuario o contraseña incorrectos.");
      } else if (data.code === "cuenta_inactiva") {
        mostrarErrorGlobal("login-global-err", data.message);
      } else {
        mostrarErrorGlobal("login-global-err", data.message || "Error al iniciar sesión.");
      }
    }
  } catch (err) {
    mostrarErrorGlobal("login-global-err", "Error de red. Verifica tu conexión.");
  } finally {
    btn.disabled = false;
    btn.textContent = "Ingresar";
  }
}

async function handleCambiarClave(e) {
  e.preventDefault();
  const btn = document.getElementById("cc-btn");
  const claveActual = document.getElementById("cc-clave-actual").value;
  const nuevaClave = document.getElementById("cc-nueva-clave").value;
  const confirmar = document.getElementById("cc-confirmar-clave").value;

  ocultarErrorGlobal("cc-global-err");
  ["cc-clave-actual", "cc-nueva-clave", "cc-confirmar-clave"].forEach((id) =>
    ocultarErrorCampo(id, id + "-err"),
  );

  btn.disabled = true;
  btn.textContent = "Cambiando...";

  try {
    const { res, data } = await fetchApi("/auth/cambiar-clave/", {
      method: "POST",
      body: JSON.stringify({
        clave_actual: claveActual,
        nueva_clave: nuevaClave,
        confirmar_clave: confirmar,
      }),
    });
    if (!res) return;
    if (res.ok && data.ok) {
      mostrarToast("Contraseña actualizada correctamente.");
      ir("pantalla-lista");
      cargarCompromisos();
    } else {
      if (data.errors) {
        for (const [campo, mensaje] of Object.entries(data.errors)) {
          const idCampo = "cc-" + campo;
          const idErr = idCampo + "-err";
          const el = document.getElementById(idCampo);
          if (el && el.tagName === "INPUT") el.setAttribute("aria-invalid", "true");
          const errEl = document.getElementById(idErr);
          if (errEl) {
            errEl.textContent = typeof mensaje === "string" ? mensaje : mensaje.join(". ");
            errEl.style.display = "block";
          }
        }
      } else {
        mostrarErrorGlobal("cc-global-err", data.message || "Error al cambiar la contraseña.");
      }
    }
  } catch (err) {
    mostrarErrorGlobal("cc-global-err", "Error de red. Verifica tu conexión.");
  } finally {
    btn.disabled = false;
    btn.textContent = "Cambiar contraseña";
  }
}

async function logout() {
  estado.token = null;
  estado.user = null;
  localStorage.removeItem(TOKEN_KEY);
  try {
    await fetchApi("/auth/logout/", { method: "POST" });
  } catch (e) {
    // ignorar errores de red al hacer logout
  }
  document.getElementById("form-login").reset();
  ir("pantalla-login");
}

// ============================================================
// Lista de compromisos
// ============================================================

async function cargarCompromisos(reset = true) {
  if (estado.cargando) return;
  if (reset) {
    estado.offset = 0;
    estado.hasMore = true;
    estado.compromisos = [];
    document.getElementById("lista-compromisos").innerHTML = "";
  }
  estado.cargando = true;

  const params = new URLSearchParams();
  params.append("limit", estado.limit);
  params.append("offset", estado.offset);
  const estadoFiltro = document.getElementById("filtro-estado").value;
  if (estadoFiltro) params.append("estado", estadoFiltro);
  if (document.getElementById("filtro-vencidos").checked) params.append("vencidos", "1");
  const busca = document.getElementById("input-busca").value.trim();
  if (busca) params.append("busca", busca);

  try {
    const { res, data } = await fetchApi("/compromisos/?" + params);
    if (!res) return;
    if (res.ok && data.ok) {
      estado.compromisos = estado.compromisos.concat(data.results || []);
      estado.offset = data.offset || 0;
      estado.limit = data.limit || 20;
      estado.hasMore = data.has_more !== false;
      renderResumen(data.results || []);
      renderCompromisos();
      document.getElementById("btn-cargar-mas").style.display =
        estado.hasMore ? "block" : "none";
      document.getElementById("lista-vacia").style.display =
        estado.compromisos.length === 0 ? "block" : "none";
    } else {
      mostrarToast("Error al cargar compromisos: " + (data.message || "desconocido"), "error");
    }
  } catch (err) {
    mostrarToast("Error de red al cargar compromisos.", "error");
  } finally {
    estado.cargando = false;
  }
}

function renderResumen(resultados) {
  let abiertos = 0, vencidos = 0, porVencer = 0;
  const hoy = new Date();
  hoy.setHours(0, 0, 0, 0);
  for (const c of resultados) {
    if (c.status === "done") continue;
    abiertos++;
    if (c.vencida) vencidos++;
    else if (c.proxima_a_vencer) porVencer++;
  }
  document.getElementById("resumen-abiertos").textContent = abiertos;
  document.getElementById("resumen-vencidos").textContent = vencidos;
  document.getElementById("resumen-por-vencer").textContent = porVencer;
}

function renderCompromisos() {
  const cont = document.getElementById("lista-compromisos");
  cont.innerHTML = "";
  for (const c of estado.compromisos) {
    const card = document.createElement("article");
    card.className = "tarjeta-compromiso";
    card.onclick = () => verDetalle(c.id);

    const estadoClase = "estado-" + (c.status || "received");
    const etiquetaEstado = {
      received: "Ingresado", pending: "Pendiente", in_progress: "En proceso",
      done: "Realizado", not_applicable: "No aplica",
    }[c.status] || c.status;

    const marcas = [];
    if (c.vencida) marcas.push('<span class="marca marca-vencido">Vencido</span>');
    if (c.proxima_a_vencer) marcas.push('<span class="marca marca-por-vencer">Por vencer</span>');

    const due = c.due_date ? new Date(c.due_date) : null;
    const fechaCompromiso = due ? due.toLocaleDateString("es-CL") : "Sin fecha";

    card.innerHTML = `
      <div class="codigo">${escapeHtml(c.code)}</div>
      <div class="titulo">${escapeHtml(c.title)}</div>
      <div class="meta">
        <span class="estado-chip ${estadoClase}">${etiquetaEstado}</span>
        <span>Compromiso: ${fechaCompromiso}</span>
        <span>Responsable: ${escapeHtml(c.responsible_name || "Sin asignar")}</span>
      </div>
      <div class="marcas">${marcas.join("")}</div>
    `;
    cont.appendChild(card);
  }
}

function escapeHtml(texto) {
  const div = document.createElement("div");
  div.textContent = texto;
  return div.innerHTML;
}

// ============================================================
// Detalle de compromiso
// ============================================================

async function verDetalle(id) {
  estado.detalleId = id;
  const cont = document.getElementById("contenido-detalle");
  cont.innerHTML = '<div style="padding:16px;color:var(--muted);">Cargando detalle...</div>';
  ir("pantalla-detalle");

  try {
    const { res, data } = await fetchApi("/compromisos/" + id + "/");
    if (!res) return;
    if (res.ok && data.ok) {
      renderDetalle(data);
    } else {
      cont.innerHTML = '<div style="padding:16px;color:var(--bad);">Error al cargar el detalle.</div>';
    }
  } catch (err) {
    cont.innerHTML = '<div style="padding:16px;color:var(--bad);">Error de red.</div>';
  }
}

function renderDetalle(d) {
  const cont = document.getElementById("contenido-detalle");
  document.getElementById("detalle-titulo").textContent = d.code + " – " + escapeHtml(d.title);

  const puedeCerrar = d.puede_cerrar;
  const fechaCompromiso = d.due_date ? new Date(d.due_date).toLocaleDateString("es-CL") : "Sin fecha";

  let html = `
    <div style="padding:12px;background:#fff;border-bottom:1px solid var(--line);">
      <div class="codigo" style="font-size:13px;">${escapeHtml(d.code)}</div>
      <div class="titulo" style="font-size:17px;margin-top:2px;">${escapeHtml(d.title)}</div>
      <div style="margin-top:8px;font-size:13px;color:var(--muted);">
        ${escapeHtml(d.delegation_name || "")} · ${escapeHtml(d.responsible_name || "Sin asignar")}
      </div>
    </div>

    <div style="padding:12px;background:#fff;">
      <div style="font-size:12px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;margin-bottom:8px;">Estado y fechas</div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <span class="estado-chip estado-${d.status}" style="flex:none;">${{
          received: "Ingresado", pending: "Pendiente", in_progress: "En proceso",
          done: "Realizado", not_applicable: "No aplica",
        }[d.status] || d.status}</span>
      </div>
      <div style="margin-top:8px;"><strong>Solicitud:</strong> ${escapeHtml(d.request_date || "—")}</div>
      <div><strong>Compromiso:</strong> ${fechaCompromiso}</div>
      ${d.completed_at ? '<div><strong>Realizado:</strong> ' + new Date(d.completed_at).toLocaleString("es-CL") + '</div>' : ""}
      <div><strong>Código de verificación:</strong> <span style="font-size:18px;font-weight:800;letter-spacing:.08em;color:var(--muni);">${escapeHtml(d.verification_code)}</span></div>
      <div style="margin-top:6px;font-size:12px;color:#666;">Escribe este código en un papel y fotógrafalo junto al trabajo.</div>
    </div>
  `;

  if (d.es_tarea) {
    html += `
      <div style="padding:12px;background:var(--warn-bg);border-radius:10px;margin-top:10px;">
        <div style="font-size:12px;font-weight:700;color:var(--warn);margin-bottom:6px;">Compromiso de tarea</div>
        <div style="font-size:13px;">Este compromiso pertenece a una tarea. Se cierra mediante la aprobación final de actividades, no desde la app móvil.</div>
      </div>
    `;
  }

  if (!puedeCerrar && !d.es_tarea) {
    html += `
      <div style="padding:12px;background:var(--bad-bg);border-radius:10px;margin-top:10px;">
        <div style="font-size:12px;font-weight:700;color:var(--bad);margin-bottom:6px;">No se puede cerrar</div>
        <div style="font-size:13px;">${escapeHtml(d.motivo_no_cerrable || "Motivo no disponible.")}</div>
      </div>
    `;
  }

  if (d.actividades && d.actividades.length) {
    html += `
      <div style="padding:12px;background:#fff;border-top:1px solid var(--line);margin-top:10px;">
        <div style="font-size:12px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;margin-bottom:8px;">Actividades</div>
    `;
    for (const act of d.actividades) {
      html += `
        <div style="padding:8px 0;border-bottom:1px solid #f0f0f0;">
          <div style="font-weight:600;font-size:14px;">${escapeHtml(act.name)}</div>
          <div style="font-size:12px;color:var(--muted);">${act.execution_date || "—"} · ${act.status || "—"}</div>
        </div>
      `;
    }
    html += `</div>`;
  }

  if (d.historial && d.historial.length) {
    html += `
      <div style="padding:12px;background:#fff;border-top:1px solid var(--line);margin-top:10px;">
        <div style="font-size:12px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;margin-bottom:8px;">Historial</div>
    `;
    for (const h of d.historial) {
      const fecha = h.created_at ? new Date(h.created_at).toLocaleString("es-CL") : "—";
      html += `
        <div style="padding:8px 0;border-bottom:1px solid #f0f0f0;">
          <div style="font-weight:600;font-size:13px;">${escapeHtml(h.kind_label || h.kind)}</div>
          <div style="font-size:12px;color:var(--muted);">${escapeHtml(h.from_value || "—")} → ${escapeHtml(h.to_value || "—")}</div>
          <div style="font-size:12px;color:var(--muted);">${escapeHtml(h.changed_by || "Sistema")} · ${fecha}</div>
          ${h.notes ? '<div style="font-size:12px;font-style:italic;color:var(--muted);">'+escapeHtml(h.notes)+'</div>' : ""}
        </div>
      `;
    }
    html += `</div>`;
  }

  if (d.comentarios && d.comentarios.length) {
    html += `
      <div style="padding:12px;background:#fff;border-top:1px solid var(--line);margin-top:10px;">
        <div style="font-size:12px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;margin-bottom:8px;">Comentarios</div>
    `;
    for (const c of d.comentarios) {
      const fecha = c.created_at ? new Date(c.created_at).toLocaleString("es-CL") : "—";
      html += `
        <div style="padding:8px 0;border-bottom:1px solid #f0f0f0;">
          <div style="font-weight:600;font-size:13px;">${escapeHtml(c.author)}</div>
          <div style="font-size:13px;">${escapeHtml(c.text)}</div>
          <div style="font-size:12px;color:var(--muted);">${fecha}</div>
        </div>
      `;
    }
    html += `</div>`;
  }

  if (puedeCerrar) {
    html += `
      <div style="padding:16px;background:#fff;border-top:1px solid var(--line);">
        <button class="btn primary block" id="btn-cerrar-detalle" style="font-size:16px;">Cerrar compromiso con foto y código</button>
      </div>
    `;
  }

  cont.innerHTML = html;

  if (puedeCerrar) {
    document.getElementById("btn-cerrar-detalle").onclick = () => abrirCerrar(d.id, d.verification_code);
  }
}

function abrirCerrar(entryId, codigoVerificacion) {
  estado.cerrarEntryId = entryId;
  const cont = document.getElementById("contenido-cerrar");
  cont.innerHTML = `
    <div style="padding:16px;">
      <div style="font-size:12px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;margin-bottom:12px;">Cerrar compromiso</div>
      <div class="field">
        <label class="fl">Código de verificación</label>
        <input class="in" type="text" id="cerrar-codigo" maxlength="8" placeholder="Escribe el código de verificación">
        <div id="cerrar-codigo-err" class="err"></div>
      </div>
      <div class="field">
        <label class="fl">Foto de respaldo</label>
        <input type="file" id="cerrar-foto" accept="image/*" capture="environment">
        <div id="cerrar-foto-err" class="err"></div>
      </div>
      <div id="cerrar-global-err" class="err-global" style="display:none;"></div>
      <button class="btn primary block" id="cerrar-btn-enviar" style="font-size:16px;">Cerrar compromiso</button>
    </div>
  `;
  ir("pantalla-cerrar");

  document.getElementById("cerrar-btn-enviar").onclick = async (e) => {
    e.preventDefault();
    const codigo = document.getElementById("cerrar-codigo").value.trim().toUpperCase();
    const fotoInput = document.getElementById("cerrar-foto");
    const foto = fotoInput.files[0];

    ocultarErrorCampo("cerrar-codigo", "cerrar-codigo-err");
    ocultarErrorCampo("cerrar-foto", "cerrar-foto-err");
    ocultarErrorGlobal("cerrar-global-err");

    const btn = document.getElementById("cerrar-btn-enviar");
    btn.disabled = true;
    btn.textContent = "Enviando...";

    try {
      const formData = new FormData();
      formData.append("codigo", codigo);
      formData.append("foto", foto);

      const res = await fetch(API_BASE + "/compromisos/" + estado.cerrarEntryId + "/cerrar/", {
        method: "POST",
        headers: { "Authorization": "Bearer " + estado.token },
        body: formData,
      });
      const data = await res.json();

      if (res.ok && data.ok) {
        mostrarToast(data.message || "Compromiso cerrado correctamente.");
        ir("pantalla-lista");
        cargarCompromisos();
      } else {
        if (data.errors) {
          for (const [campo, mensaje] of Object.entries(data.errors)) {
            const idCampo = "cerrar-" + campo;
            const idErr = idCampo + "-err";
            const errEl = document.getElementById(idErr);
            if (errEl) {
              errEl.textContent = typeof mensaje === "string" ? mensaje : mensaje.join(". ");
              errEl.style.display = "block";
            }
          }
        } else {
          mostrarErrorGlobal("cerrar-global-err", data.message || "Error al cerrar.");
        }
      }
    } catch (err) {
      mostrarErrorGlobal("cerrar-global-err", "Error de red. Verifica tu conexión.");
    } finally {
      btn.disabled = false;
      btn.textContent = "Cerrar compromiso";
    }
  };
}

// ============================================================
// Subir evidencia
// ============================================================

async function abrirEvidencia(entryId) {
  estado.evidenciaEntryId = entryId;
  const cont = document.getElementById("contenido-evidencia");
  const { res, data } = await fetchApi("/compromisos/" + entryId + "/");
  if (!res || !res.ok || !data.ok) {
    cont.innerHTML = '<div style="padding:16px;color:var(--bad);">Error al cargar actividades.</div>';
    ir("pantalla-evidencia");
    return;
  }
  const actividades = data.actividades || [];
  let html = '<div style="padding:16px;">';
  html += '<div style="font-size:12px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;margin-bottom:12px;">Subir evidencia</div>';
  if (actividades.length > 1) {
    html += '<div class="field"><label class="fl">Actividad</label><select id="evidencia-actividad" class="in">';
    for (const act of actividades) {
      html += '<option value="' + act.id + '">' + escapeHtml(act.name) + '</option>';
    }
    html += '</select></div>';
  } else if (actividades.length === 1) {
    html += '<input type="hidden" id="evidencia-actividad" value="' + actividades[0].id + '">';
    html += '<div style="font-size:13px;color:var(--muted);margin-bottom:8px;">Actividad: ' + escapeHtml(actividades[0].name) + '</div>';
  } else {
    html += '<div style="font-size:13px;color:var(--bad);">No hay actividades para subir evidencia.</div>';
  }
  html += `
    <div class="field">
      <label class="fl">Foto</label>
      <input type="file" id="evidencia-foto" accept="image/*" capture="environment">
      <div id="evidencia-preview" style="margin-top:8px;"></div>
      <div id="evidencia-foto-err" class="err"></div>
    </div>
    <div id="evidencia-global-err" class="err-global" style="display:none;"></div>
    <button class="btn primary block" id="evidencia-btn-enviar" style="font-size:16px;">Subir evidencia</button>
  `;
  html += "</div>";
  cont.innerHTML = html;
  ir("pantalla-evidencia");

  const fotoInput = document.getElementById("evidencia-foto");
  const preview = document.getElementById("evidencia-preview");
  fotoInput.onchange = (e) => {
    const file = e.target.files[0];
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      mostrarErrorCampo("evidencia-foto", "evidencia-foto-err", "Selecciona una imagen válida.");
      return;
    }
    ocultarErrorCampo("evidencia-foto", "evidencia-foto-err");
    const url = URL.createObjectURL(file);
    preview.innerHTML = '<img src="' + url + '" style="max-width:100%;height:auto;border-radius:8px;border:1px solid var(--line);">';
  };

  document.getElementById("evidencia-btn-enviar").onclick = async (e) => {
    e.preventDefault();
    const fotoInput2 = document.getElementById("evidencia-foto");
    const foto = fotoInput2.files[0];
    const actividadId = document.getElementById("evidencia-actividad").value;

    ocultarErrorCampo("evidencia-foto", "evidencia-foto-err");
    ocultarErrorGlobal("evidencia-global-err");

    if (!foto) {
      mostrarErrorCampo("evidencia-foto", "evidencia-foto-err", "Selecciona una foto.");
      return;
    }
    if (!foto.type.startsWith("image/")) {
      mostrarErrorCampo("evidencia-foto", "evidencia-foto-err", "El archivo debe ser una imagen.");
      return;
    }
    if (foto.size > 2 * 1024 * 1024) {
      mostrarErrorCampo("evidencia-foto", "evidencia-foto-err", "La imagen es demasiado grande (máx. 2 MB).");
      return;
    }

    const btn = document.getElementById("evidencia-btn-enviar");
    btn.disabled = true;
    btn.textContent = "Subiendo...";

    try {
      const formData = new FormData();
      formData.append("foto", foto);
      formData.append("actividad_id", actividadId);

      const res = await fetch(API_BASE + "/compromisos/" + estado.evidenciaEntryId + "/evidencia/", {
        method: "POST",
        headers: { "Authorization": "Bearer " + estado.token },
        body: formData,
      });
      const data = await res.json();

      if (res.ok && data.ok) {
        mostrarToast(data.message || "Evidencia subida correctamente.");
        ir("pantalla-lista");
      } else {
        if (data.errors) {
          for (const [campo, mensaje] of Object.entries(data.errors)) {
            const idCampo = "evidencia-" + campo;
            const idErr = idCampo + "-err";
            const errEl = document.getElementById(idErr);
            if (errEl) {
              errEl.textContent = typeof mensaje === "string" ? mensaje : mensaje.join(". ");
              errEl.style.display = "block";
            }
          }
        } else {
          mostrarErrorGlobal("evidencia-global-err", data.message || "Error al subir evidencia.");
        }
      }
    } catch (err) {
      mostrarErrorGlobal("evidencia-global-err", "Error de red. Verifica tu conexión.");
    } finally {
      btn.disabled = false;
      btn.textContent = "Subir evidencia";
    }
  };

// ============================================================
// Perfil
// ============================================================

async function cargarPerfil() {
  const cont = document.getElementById("contenido-perfil");
  const { res, data } = await fetchApi("/auth/user/");
  if (!res || !res.ok || !data.ok) {
    cont.innerHTML = '<div style="padding:16px;color:var(--bad);">Error al cargar perfil.</div>';
    ir("pantalla-perfil");
    return;
  }
  const u = data.user;
  cont.innerHTML = `
    <div style="padding:16px;">
      <div style="font-size:12px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;margin-bottom:16px;">Perfil</div>
      <div style="background:#fff;border:1px solid var(--line);border-radius:10px;padding:16px;">
        <div><strong>Usuario:</strong> ${escapeHtml(u.username || "")}</div>
        <div><strong>Correo:</strong> ${escapeHtml(u.email || "—")}</div>
        <div><strong>Nombre:</strong> ${escapeHtml(u.full_name || "")}</div>
        <div><strong>RUT:</strong> ${escapeHtml(u.rut || "—")}</div>
        <div><strong>Rol:</strong> ${escapeHtml(u.role || "—")}</div>
        <div><strong>Alcance:</strong> ${escapeHtml(u.scope || "—")}</div>
        ${data.debe_cambiar_clave ? '<div style="margin-top:8px;color:var(--bad);font-weight:600;">Debes cambiar tu contraseña.</div>' : ""}
      </div>
      <div style="margin-top:16px;">
        <button class="btn block" id="btn-cerrar-sesion-perfil" style="color:var(--bad);background:transparent;border:1px solid var(--bad);font-weight:600;">Cerrar sesión</button>
      </div>
    </div>
  `;
  ir("pantalla-perfil");
  document.getElementById("btn-cerrar-sesion-perfil").onclick = logout;
}

// ============================================================
// Inicialización
// ============================================================

document.addEventListener("DOMContentLoaded", () => {
  const tokenGuardado = localStorage.getItem(TOKEN_KEY);
  if (tokenGuardado) {
    estado.token = tokenGuardado;
  }

  document.getElementById("form-login").onsubmit = handleLogin;
  document.getElementById("login-toggle-pw").onclick = () => {
    const inp = document.getElementById("login-password");
    const btn = document.getElementById("login-toggle-pw");
    if (inp.type === "password") {
      inp.type = "text";
      btn.textContent = "Ocultar";
    } else {
      inp.type = "password";
      btn.textContent = "Mostrar";
    }
  };

  document.getElementById("form-cambiar-clave").onsubmit = handleCambiarClave;

  document.getElementById("filtro-estado").onchange = () => cargarCompromisos(true);
  document.getElementById("filtro-vencidos").onchange = () => cargarCompromisos(true);
  document.getElementById("input-busca").oninput = (e) => {
    clearTimeout(window._buscaTimer);
    window._buscaTimer = setTimeout(() => cargarCompromisos(true), 300);
  };
  document.getElementById("btn-cargar-mas").onclick = () => cargarCompromisos(false);

  document.getElementById("btn-menu").onclick = () => {
    const drawer = document.getElementById("drawer-menu");
    const overlay = document.getElementById("overlay-menu");
    const open = !drawer.classList.contains("open");
    drawer.classList.toggle("open");
    overlay.style.display = open ? "block" : "none";
  };
  document.getElementById("overlay-menu").onclick = () => {
    document.getElementById("drawer-menu").classList.remove("open");
    document.getElementById("overlay-menu").style.display = "none";
  };

  document.getElementById("btn-perfil").onclick = () => cargarPerfil();
  document.getElementById("btn-cerrar-sesion").onclick = logout;
  document.getElementById("drawer-perfil").onclick = () => cargarPerfil();
  document.getElementById("drawer-cerrar-sesion").onclick = logout;
  document.getElementById("btn-volver-lista").onclick = () => { ir("pantalla-lista"); };
  document.getElementById("btn-volver-evidencia").onclick = () => { ir("pantalla-lista"); };
  document.getElementById("btn-volver-cerrar").onclick = () => { ir("pantalla-lista"); };
  document.getElementById("btn-volver-perfil").onclick = () => { ir("pantalla-lista"); };

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/movil/sw.js", { scope: "/movil/" }).then((reg) => {
      console.log("[SW] Registrado:", reg.scope);
    }).catch((err) => {
      console.warn("[SW] Error al registrar:", err);
    });
  }

  if (estado.token) {
    fetchApi("/auth/user/").then(({ res, data }) => {
      if (res && res.ok && data.ok) {
        estado.user = data.user;
        document.getElementById("drawer-usuario").textContent =
          (estado.user.full_name || "") + " · " + (estado.user.role || "");
        if (data.debe_cambiar_clave) {
          ir("pantalla-cambiar-clave");
        } else {
          ir("pantalla-lista");
          cargarCompromisos();
        }
      } else {
        ir("pantalla-login");
      }
    });
  } else {
    ir("pantalla-login");
  }
});