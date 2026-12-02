/* Panel de Incidencias IT — Lógica sencilla y clara (4 KPIs + 3 secciones). */
"use strict";

(() => {
  const D = JSON.parse(document.getElementById("datos").textContent);
  const $ = (s) => document.querySelector(s);
  const $$ = (s) => [...document.querySelectorAll(s)];

  const POR_PAGINA = 10;
  const CLAVE_TEMA = "panel-it-tema";
  const CLAVE_ESTADOS = "panel-it-estados";
  const NIVELES = D.niveles || ["Crítica", "Alta", "Media", "Leve"];
  const ESTADOS = D.estados || ["Pendiente", "En curso", "Resuelta"];

  const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
  const num = (n) => Number(n || 0).toLocaleString("es-ES");
  const pct = (parte, total) => (total ? (parte / total * 100).toFixed(1).replace(".", ",") + " %" : "0 %");
  const norm = (t) => String(t ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  const fmtFecha = (iso) => (iso ? iso.split("-").reverse().join("/") : "—");

  const claseSev = (sev) => ({
    "Crítica": "sev-critica",
    "Alta": "sev-alta",
    "Media": "sev-media",
    "Leve": "sev-leve",
  }[sev] || "sev-media");

  const claseEstado = (est) => ({
    "Pendiente": "est-pendiente",
    "En curso": "est-curso",
    "Resuelta": "est-resuelta",
  }[est] || "est-pendiente");

  // ── Desempaquetar registros compactos ───────────────────────────────────
  const S = D.S || [];
  const cad = (i) => (i >= 0 ? S[i] : null);

  const TODOS = (D.I || []).map((r) => {
    const campos = [];
    for (let i = 0; i < r[11].length; i += 2) {
      campos.push([cad(r[11][i]), cad(r[11][i + 1])]);
    }
    const anomalias = r[9].map((a) => ({
      tipo: cad(a[0]) || "Motivo sin clasificar",
      campo: cad(a[1]) || "",
      regla: cad(a[2]) || "",
      motivo: cad(a[3]) || "",
      valor: cad(a[4]) || "",
    }));
    const equipo = cad(r[5]) || "";
    const cat = cad(r[3]) || "";
    const marca = cad(r[4]) || "";
    const desc = cad(r[8]) || "";
    const id = cad(r[0]) || "";
    const fechaIso = cad(r[6]);
    const fechaXml = cad(r[7]) || "";
    return {
      id,
      valida: !!r[1],
      sev: cad(r[2]) || "Media",
      cat,
      marca,
      equipo,
      fechaIso,
      fechaTexto: fmtFecha(fechaIso),
      fechaXml: fechaXml || fmtFecha(fechaIso),
      desc,
      anomalias,
      motivoPrincipal: anomalias.length ? anomalias[0].tipo : "",
      reparada: !!r[10],
      campos,
      busqueda: norm(`${id} ${equipo} ${cat} ${marca} ${desc} ${anomalias.map((a) => `${a.tipo} ${a.motivo}`).join(" ")}`),
    };
  });

  const VALIDAS = TODOS.filter((r) => r.valida);
  const ANOMALAS = TODOS.filter((r) => !r.valida);

  // ── Estados de incidencias (iniciales desde gestion.json + localStorage) ─
  function cargarEstados() {
    const base = { ...(D.seguimiento || {}) };
    try {
      const local = JSON.parse(localStorage.getItem(CLAVE_ESTADOS) || "{}");
      if (local && typeof local === "object") {
        for (const [id, est] of Object.entries(local)) {
          if (ESTADOS.includes(est)) base[id] = est;
        }
      }
    } catch (_) {}
    return base;
  }

  function guardarEstado(id, nuevoEstado) {
    if (!ESTADOS.includes(nuevoEstado)) return;
    ST.estados[id] = nuevoEstado;
    try {
      localStorage.setItem(CLAVE_ESTADOS, JSON.stringify(ST.estados));
    } catch (_) {}
  }

  const estadoDe = (id) => ST.estados[id] || ESTADOS[0];

  const ST = {
    rol: null,
    estados: cargarEstados(),
    valFiltradas: VALIDAS,
    valPag: 1,
    anomFiltradas: ANOMALAS,
    anomPag: 1,
    graficos: {},
  };

  const esTecnico = () => ST.rol === "Técnico";

  // ── 4 Tarjetas KPI básicas ──────────────────────────────────────────────
  function renderKpis() {
    const total = TODOS.length;
    const nVal = VALIDAS.length;
    const nAnom = ANOMALAS.length;
    const nCrit = VALIDAS.filter((r) => r.sev === "Crítica").length;

    const tarjetas = [
      { etiqueta: "Total leídas", valor: num(total), sub: "Registros en el archivo XML", color: "#2563eb" },
      { etiqueta: "Incidencias válidas", valor: num(nVal), sub: `${pct(nVal, total)} del total`, color: "#16a34a" },
      { etiqueta: "Descartadas (Anomalías)", valor: num(nAnom), sub: `${pct(nAnom, total)} del total`, color: "#dc2626" },
      { etiqueta: "Críticas", valor: num(nCrit), sub: "Máxima prioridad", color: "#ea580c" },
    ];

    $("#kpis").innerHTML = tarjetas.map((k) => `
      <article class="kpi" style="--c:${k.color}">
        <div class="kpi-etiqueta">${esc(k.etiqueta)}</div>
        <div class="kpi-valor">${esc(k.valor)}</div>
        <div class="kpi-sub">${esc(k.sub)}</div>
      </article>`).join("");
  }

  // ── 3 Gráficos resumen (Chart.js) ───────────────────────────────────────
  function paletaGraficos() {
    const oscuro = document.documentElement.dataset.tema === "oscuro";
    return {
      texto: oscuro ? "#cbd5e1" : "#334155",
      rejilla: oscuro ? "rgba(148, 163, 184, 0.14)" : "rgba(15, 23, 42, 0.08)",
      borde: oscuro ? "#161d2b" : "#ffffff",
    };
  }

  function destruirGraficos() {
    Object.values(ST.graficos).forEach((g) => g && g.destroy());
    ST.graficos = {};
  }

  function renderGraficos() {
    if (typeof window.Chart === "undefined") {
      $("#sin-graficos").hidden = false;
      return;
    }
    $("#sin-graficos").hidden = true;
    destruirGraficos();
    const pal = paletaGraficos();

    // 1. Válidas vs. Descartadas (Donut)
    ST.graficos.validez = new Chart($("#g-validez"), {
      type: "doughnut",
      data: {
        labels: ["Incidencias válidas", "Descartadas (Anomalías)"],
        datasets: [{
          data: [VALIDAS.length, ANOMALAS.length],
          backgroundColor: ["#16a34a", "#dc2626"],
          borderColor: pal.borde,
          borderWidth: 3,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "62%",
        plugins: {
          legend: {
            position: "bottom",
            labels: { color: pal.texto, padding: 14, font: { size: 12 } },
          },
        },
      },
    });

    // 2. Incidencias por gravedad (Barras verticales)
    const porSev = NIVELES.map((n) => VALIDAS.filter((r) => r.sev === n).length);
    ST.graficos.gravedad = new Chart($("#g-gravedad"), {
      type: "bar",
      data: {
        labels: NIVELES,
        datasets: [{
          label: "Incidencias",
          data: porSev,
          backgroundColor: ["#dc2626", "#ea580c", "#eab308", "#2563eb"],
          borderRadius: 8,
          maxBarThickness: 54,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { color: pal.texto }, grid: { display: false } },
          y: { beginAtZero: true, ticks: { color: pal.texto, precision: 0 }, grid: { color: pal.rejilla } },
        },
      },
    });

    // 3. Equipos con más incidencias (Barras horizontales simples)
    const conteo = new Map();
    for (const r of VALIDAS) {
      const clave = (r.equipo || r.cat || "Sin especificar").trim();
      conteo.set(clave, (conteo.get(clave) || 0) + 1);
    }
    const top = [...conteo.entries()].sort((a, b) => b[1] - a[1]).slice(0, 8);

    ST.graficos.equipos = new Chart($("#g-equipos"), {
      type: "bar",
      data: {
        labels: top.map(([etiqueta]) => (etiqueta.length > 30 ? etiqueta.slice(0, 29) + "…" : etiqueta)),
        datasets: [{
          label: "Incidencias",
          data: top.map(([, n]) => n),
          backgroundColor: "#2563eb",
          borderRadius: 6,
          maxBarThickness: 26,
        }],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { beginAtZero: true, ticks: { color: pal.texto, precision: 0 }, grid: { color: pal.rejilla } },
          y: { ticks: { color: pal.texto }, grid: { display: false } },
        },
      },
    });

    // 4. Marcas con más incidencias (Barras horizontales — solo marcas reales)
    const marcasFuente = Array.isArray(D.marcas) && D.marcas.length
      ? D.marcas
      : [...VALIDAS.reduce((acc, r) => {
          if (r.marca) acc.set(r.marca, (acc.get(r.marca) || 0) + 1);
          return acc;
        }, new Map()).entries()].sort((a, b) => b[1] - a[1]);
    const topMarcas = marcasFuente.slice(0, 8);

    ST.graficos.marcas = new Chart($("#g-marcas"), {
      type: "bar",
      data: {
        labels: topMarcas.length ? topMarcas.map(([m]) => m) : ["Sin marcas detectadas"],
        datasets: [{
          label: "Incidencias",
          data: topMarcas.length ? topMarcas.map(([, n]) => n) : [0],
          backgroundColor: "#0891b2",
          borderRadius: 6,
          maxBarThickness: 26,
        }],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { beginAtZero: true, ticks: { color: pal.texto, precision: 0 }, grid: { color: pal.rejilla } },
          y: { ticks: { color: pal.texto }, grid: { display: false } },
        },
      },
    });
  }

  function redimensionarGraficos() {
    requestAnimationFrame(() => {
      Object.values(ST.graficos).forEach((g) => g && g.resize());
    });
  }

  // ── 2. Listado de incidencias válidas ───────────────────────────────────
  function controlEstadoHtml(id) {
    const actual = estadoDe(id);
    if (!esTecnico()) {
      return `<span class="etiqueta ${claseEstado(actual)}">${esc(actual)}</span>`;
    }
    return `<select class="select-estado ${claseEstado(actual)}" data-estado-id="${esc(id)}" aria-label="Estado de la incidencia ${esc(id)}">
      ${ESTADOS.map((e) => `<option value="${esc(e)}" ${e === actual ? "selected" : ""}>${esc(e)}</option>`).join("")}
    </select>`;
  }

  function filtrarValidas(reiniciarPagina = true) {
    const q = norm($("#val-texto").value);
    const sev = $("#val-gravedad").value;
    const est = $("#val-estado").value;

    ST.valFiltradas = VALIDAS.filter((r) => {
      if (sev && r.sev !== sev) return false;
      if (est && estadoDe(r.id) !== est) return false;
      if (q && !r.busqueda.includes(q)) return false;
      return true;
    });

    if (reiniciarPagina) ST.valPag = 1;
    renderValidas();
  }

  function renderValidas() {
    const lista = ST.valFiltradas;
    const total = lista.length;
    const totalPags = Math.max(1, Math.ceil(total / POR_PAGINA));
    if (ST.valPag > totalPags) ST.valPag = totalPags;
    const inicio = (ST.valPag - 1) * POR_PAGINA;
    const pagina = lista.slice(inicio, inicio + POR_PAGINA);

    $("#badge-validas").textContent = total === VALIDAS.length
      ? `${num(VALIDAS.length)} incidencias`
      : `${num(total)} de ${num(VALIDAS.length)}`;

    $("#val-contador").textContent = total
      ? `Mostrando ${num(inicio + 1)}–${num(inicio + pagina.length)} de ${num(total)} incidencias válidas`
      : "No hay incidencias que coincidan con el filtro.";

    if (!pagina.length) {
      $("#val-lista").innerHTML = `<p class="vacio">No se encontraron incidencias válidas con los filtros actuales.</p>`;
      $("#val-paginacion").innerHTML = "";
      return;
    }

    const equipoHtml = (r) => {
      const principal = r.equipo || r.cat || "Sin especificar";
      const secundario = [r.cat && r.cat !== principal ? r.cat : "", r.marca].filter(Boolean).join(" · ");
      return `<strong>${esc(principal)}</strong>${secundario ? `<small>${esc(secundario)}</small>` : ""}`;
    };

    const tabla = `
      <div class="tabla-env">
        <table class="tabla">
          <thead>
            <tr>
              <th>ID</th>
              <th>Fecha</th>
              <th>Equipo / Categoría</th>
              <th>Gravedad</th>
              <th>Descripción</th>
              <th>Estado</th>
            </tr>
          </thead>
          <tbody>
            ${pagina.map((r) => `
              <tr>
                <td class="col-id">#${esc(r.id)}</td>
                <td class="col-fecha">${esc(r.fechaTexto)}</td>
                <td class="col-equipo">${equipoHtml(r)}</td>
                <td><span class="etiqueta ${claseSev(r.sev)}">${esc(r.sev)}</span></td>
                <td class="col-desc">${esc(r.desc || "—")}</td>
                <td>${controlEstadoHtml(r.id)}</td>
              </tr>`).join("")}
          </tbody>
        </table>
      </div>`;

    const tarjetas = `
      <div class="tarjetas-movil">
        ${pagina.map((r) => `
          <article class="tarjeta-item">
            <div class="tarjeta-top">
              <span class="col-id">#${esc(r.id)}</span>
              <span class="etiqueta ${claseSev(r.sev)}">${esc(r.sev)}</span>
            </div>
            <div class="tarjeta-meta">${esc(r.fechaTexto)} · ${esc(r.equipo || r.cat || "Sin especificar")}${r.marca ? ` (${esc(r.marca)})` : ""}</div>
            <p class="tarjeta-desc">${esc(r.desc || "—")}</p>
            <div class="tarjeta-pie">
              <span class="tarjeta-meta" style="margin:0">Estado:</span>
              ${controlEstadoHtml(r.id)}
            </div>
          </article>`).join("")}
      </div>`;

    $("#val-lista").innerHTML = tabla + tarjetas;
    renderPaginacion("#val-paginacion", ST.valPag, totalPags, (p) => {
      ST.valPag = p;
      renderValidas();
    });
  }

  // ── 3. Incidencias descartadas (Anomalías) ──────────────────────────────
  function poblarMotivos() {
    const motivos = [...new Set(ANOMALAS.flatMap((r) => r.anomalias.map((a) => a.tipo)).filter(Boolean))].sort();
    $("#anom-motivo").innerHTML = `<option value="">Motivo: Todos</option>` +
      motivos.map((m) => `<option value="${esc(m)}">${esc(m)}</option>`).join("");
  }

  function filtrarAnomalas(reiniciarPagina = true) {
    const q = norm($("#anom-texto").value);
    const motivo = $("#anom-motivo").value;

    ST.anomFiltradas = ANOMALAS.filter((r) => {
      if (motivo && !r.anomalias.some((a) => a.tipo === motivo)) return false;
      if (q && !r.busqueda.includes(q)) return false;
      return true;
    });

    if (reiniciarPagina) ST.anomPag = 1;
    renderAnomalas();
  }

  function renderAnomalas() {
    const lista = ST.anomFiltradas;
    const total = lista.length;
    const totalPags = Math.max(1, Math.ceil(total / POR_PAGINA));
    if (ST.anomPag > totalPags) ST.anomPag = totalPags;
    const inicio = (ST.anomPag - 1) * POR_PAGINA;
    const pagina = lista.slice(inicio, inicio + POR_PAGINA);

    $("#badge-anomalias").textContent = total === ANOMALAS.length
      ? `${num(ANOMALAS.length)} descartadas`
      : `${num(total)} de ${num(ANOMALAS.length)}`;

    $("#anom-contador").textContent = total
      ? `Mostrando ${num(inicio + 1)}–${num(inicio + pagina.length)} de ${num(total)} incidencias descartadas`
      : "No hay incidencias descartadas que coincidan con el filtro.";

    if (!pagina.length) {
      $("#anom-lista").innerHTML = `<p class="vacio">No se encontraron incidencias descartadas con los filtros actuales.</p>`;
      $("#anom-paginacion").innerHTML = "";
      return;
    }

    const tabla = `
      <div class="tabla-env">
        <table class="tabla">
          <thead>
            <tr>
              <th>ID</th>
              <th>Motivo</th>
              <th>Fecha XML</th>
              <th>Descripción original</th>
              <th class="col-accion">Detalle</th>
            </tr>
          </thead>
          <tbody>
            ${pagina.map((r) => `
              <tr>
                <td class="col-id">#${esc(r.id)}</td>
                <td><span class="motivo-chip">${esc(r.motivoPrincipal || "Anomalía")}</span></td>
                <td class="col-fecha">${esc(r.fechaXml || "—")}</td>
                <td class="col-desc">${esc(r.desc || "—")}</td>
                <td class="col-accion"><button class="boton boton-discreto boton-sm" type="button" data-ver-anom="${esc(r.id)}">Ver detalle</button></td>
              </tr>`).join("")}
          </tbody>
        </table>
      </div>`;

    const tarjetas = `
      <div class="tarjetas-movil">
        ${pagina.map((r) => `
          <article class="tarjeta-item">
            <div class="tarjeta-top">
              <span class="col-id">#${esc(r.id)}</span>
              <span class="motivo-chip">${esc(r.motivoPrincipal || "Anomalía")}</span>
            </div>
            <div class="tarjeta-meta">Fecha XML: ${esc(r.fechaXml || "—")}</div>
            <p class="tarjeta-desc">${esc(r.desc || "—")}</p>
            <div class="tarjeta-pie">
              <button class="boton boton-discreto boton-sm" type="button" data-ver-anom="${esc(r.id)}">Ver detalle</button>
            </div>
          </article>`).join("")}
      </div>`;

    $("#anom-lista").innerHTML = tabla + tarjetas;
    renderPaginacion("#anom-paginacion", ST.anomPag, totalPags, (p) => {
      ST.anomPag = p;
      renderAnomalas();
    });
  }

  // ── Paginación común (Anterior / Siguiente) ─────────────────────────────
  function renderPaginacion(selector, actual, totalPags, onCambiar) {
    const nav = $(selector);
    if (totalPags <= 1) {
      nav.innerHTML = "";
      return;
    }
    nav.innerHTML = `
      <button class="boton boton-discreto boton-sm" type="button" data-ir="${actual - 1}" ${actual <= 1 ? "disabled" : ""}>← Anterior</button>
      <span class="paginacion-info">Página ${num(actual)} de ${num(totalPags)}</span>
      <button class="boton boton-discreto boton-sm" type="button" data-ir="${actual + 1}" ${actual >= totalPags ? "disabled" : ""}>Siguiente →</button>`;
    nav.onclick = (e) => {
      const btn = e.target.closest("button[data-ir]");
      if (!btn || btn.disabled) return;
      onCambiar(Number(btn.dataset.ir));
    };
  }

  // ── Descarga de incidencies.json y cuarentena.csv ───────────────────────
  function descargarArchivo(nombre, contenido, tipoMime) {
    const url = URL.createObjectURL(new Blob([contenido], { type: `${tipoMime};charset=utf-8` }));
    const a = Object.assign(document.createElement("a"), { href: url, download: nombre });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }

  function incidenciesJsonTexto() {
    const registros = VALIDAS.map((r) => {
      const fila = { id: r.id };
      for (const [nombre, valor] of r.campos) {
        fila[nombre] = valor ?? "";
      }
      fila.gravedad = r.sev;
      fila.categoria = r.cat;
      fila.marca = r.marca;
      fila.estado = estadoDe(r.id);
      return fila;
    });
    return JSON.stringify(registros, null, 2) + "\n";
  }

  function descargarJson() {
    descargarArchivo("incidencies.json", incidenciesJsonTexto(), "application/json");
  }

  function csvCelda(valor) {
    const t = String(valor ?? "");
    return /[",\r\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t;
  }

  function cuarentenaCsvTexto(lista) {
    const filas = [["id", "tipo_anomalia", "campo_afectado", "regla", "motivo", "valor_detectado", "auto_reparada"]];
    for (const r of lista) {
      for (const a of r.anomalias) {
        filas.push([
          r.id,
          a.tipo,
          a.campo,
          a.regla,
          a.motivo,
          String(a.valor || "").split(/\s+/).filter(Boolean).join(" ").slice(0, 500),
          r.reparada ? "sí" : "no",
        ]);
      }
    }
    return "\ufeff" + filas.map((f) => f.map(csvCelda).join(",")).join("\r\n") + "\r\n";
  }

  function descargarCsv() {
    const objetivo = ST.anomFiltradas.length ? ST.anomFiltradas : ANOMALAS;
    descargarArchivo("cuarentena.csv", cuarentenaCsvTexto(objetivo), "text/csv");
  }

  // ── Modal de detalle de anomalía ────────────────────────────────────────
  const modal = $("#modal");

  function abrirDetalleAnomalia(id) {
    const inc = ANOMALAS.find((r) => r.id === id);
    if (!inc) return;
    $("#modal-titulo").textContent = `Incidencia descartada #${inc.id}`;
    const motivosHtml = inc.anomalias.map((a) => `
      <li><strong>${esc(a.tipo)}:</strong> ${esc(a.motivo || a.regla)}${a.campo ? ` <em>(${esc(a.campo)})</em>` : ""}</li>
    `).join("");

    const camposHtml = inc.campos.map(([nombre, valor]) => `
      <div class="campo-fila">
        <dt>${esc(nombre)}</dt>
        <dd>${valor ? esc(valor) : "<em>(vacío)</em>"}</dd>
      </div>`).join("");

    $("#modal-cuerpo").innerHTML = `
      <div class="modal-alerta">
        <h3>¿Por qué se descartó?</h3>
        <ul>${motivosHtml || "<li>No cumple los criterios de validación.</li>"}</ul>
      </div>
      <h3 class="modal-campos-titulo">Contenido original del XML</h3>
      <dl class="lista-campos">${camposHtml}</dl>`;
    modal.showModal();
  }

  $("#modal-cerrar").addEventListener("click", () => modal.close());
  modal.addEventListener("click", (e) => { if (e.target === modal) modal.close(); });

  // ── Tema Claro / Oscuro ─────────────────────────────────────────────────
  function aplicarTema(tema) {
    const esOscuro = tema === "oscuro";
    if (esOscuro) document.documentElement.dataset.tema = "oscuro";
    else delete document.documentElement.dataset.tema;
    try { localStorage.setItem(CLAVE_TEMA, esOscuro ? "oscuro" : "claro"); } catch (_) {}
    $$("#selector-tema button").forEach((b) => {
      b.setAttribute("aria-pressed", String(b.dataset.tema === (esOscuro ? "oscuro" : "claro")));
    });
    renderGraficos();
  }

  $("#selector-tema").addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-tema]");
    if (btn) aplicarTema(btn.dataset.tema);
  });

  // ── Exportar PDF / Imprimir y Exportar JSON ─────────────────────────────
  $("#btn-imprimir").addEventListener("click", () => {
    window.print();
  });
  $("#btn-exportar-json").addEventListener("click", descargarJson);
  $("#val-exportar-json").addEventListener("click", descargarJson);

  // ── Eventos de filtros, acordeones y estados ────────────────────────────
  $("#acc-graficos").addEventListener("toggle", (e) => {
    if (e.target.open) redimensionarGraficos();
  });

  $("#val-texto").addEventListener("input", () => filtrarValidas(true));
  $("#val-gravedad").addEventListener("change", () => filtrarValidas(true));
  $("#val-estado").addEventListener("change", () => filtrarValidas(true));
  $("#val-limpiar").addEventListener("click", () => {
    $("#val-texto").value = "";
    $("#val-gravedad").value = "";
    $("#val-estado").value = "";
    filtrarValidas(true);
  });

  $("#val-lista").addEventListener("change", (e) => {
    const sel = e.target.closest("select[data-estado-id]");
    if (!sel || !esTecnico()) return;
    guardarEstado(sel.dataset.estadoId, sel.value);
    sel.className = `select-estado ${claseEstado(sel.value)}`;
    if ($("#val-estado").value) filtrarValidas(false);
  });

  $("#anom-texto").addEventListener("input", () => filtrarAnomalas(true));
  $("#anom-motivo").addEventListener("change", () => filtrarAnomalas(true));
  $("#anom-limpiar").addEventListener("click", () => {
    $("#anom-texto").value = "";
    $("#anom-motivo").value = "";
    filtrarAnomalas(true);
  });
  $("#descargar-cuarentena").addEventListener("click", descargarCsv);

  $("#anom-lista").addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-ver-anom]");
    if (btn) abrirDetalleAnomalia(btn.dataset.verAnom);
  });

  // ── Inicialización ──────────────────────────────────────────────────────
  function ponerRol(rol) {
    ST.rol = rol;
    renderValidas();
    if (modal.open) modal.close();
  }

  const temaInicial = document.documentElement.dataset.tema === "oscuro" ? "oscuro" : "claro";
  $$("#selector-tema button").forEach((b) => {
    b.setAttribute("aria-pressed", String(b.dataset.tema === temaInicial));
  });

  renderKpis();
  poblarMotivos();
  renderGraficos();
  filtrarValidas(true);
  filtrarAnomalas(true);
  document.documentElement.dataset.listo = "1";

  window.Dashboard = {
    ST,
    VALIDAS,
    ANOMALAS,
    ponerRol,
    redimensionarGraficos,
    incidenciesJsonTexto,
    cuarentenaCsvTexto,
    estadoDe,
  };
})();
