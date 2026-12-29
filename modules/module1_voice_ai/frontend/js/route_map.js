/* Interactive Live Location Tracker & Shortest Safe Emergency Route Map (Leaflet + OpenStreetMap + OSRM) */
window.VoxTelRouteMap = (() => {
  const { escapeHtml } = window.VoxTelViews;
  let map = null;
  let userMarker = null;
  let accuracyCircle = null;
  let poiLayer = null;
  let routeLayer = null;
  let watchId = null;
  let origin = { lat: 12.9716, lon: 77.5946 };
  let lastRouteResult = null;
  let toastFn = () => {};
  let getUserFn = () => null;
  let getLangFn = () => "en-IN";

  function ensureMap() {
    if (map || typeof L === "undefined") {
      if (map) setTimeout(() => map.invalidateSize(), 150);
      return;
    }
    map = L.map("emergency-map").setView([origin.lat, origin.lon], 14);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    poiLayer = L.layerGroup().addTo(map);
    routeLayer = L.layerGroup().addTo(map);
    updateUserMarker(origin.lat, origin.lon, null);

    // Allow clicking anywhere on the map to set current position manually
    map.on("click", (e) => {
      origin = { lat: e.latlng.lat, lon: e.latlng.lng };
      updateUserMarker(origin.lat, origin.lon, null);
      document.getElementById("route-live-readout").textContent =
        `📍 Origin set: ${origin.lat.toFixed(4)}, ${origin.lon.toFixed(4)}`;
      findRoute();
    });
    setTimeout(() => map.invalidateSize(), 200);
  }

  function updateUserMarker(lat, lon, accuracyM) {
    if (!map) return;
    if (userMarker) map.removeLayer(userMarker);
    if (accuracyCircle) map.removeLayer(accuracyCircle);

    userMarker = L.circleMarker([lat, lon], {
      radius: 9,
      fillColor: "#2563eb",
      color: "#ffffff",
      weight: 3,
      opacity: 1,
      fillOpacity: 1,
    })
      .addTo(map)
      .bindPopup("<strong>📍 Your Location</strong><br/>Click map or start Live Tracking to move.");

    if (accuracyM && accuracyM > 5) {
      accuracyCircle = L.circle([lat, lon], {
        radius: Math.min(accuracyM, 500),
        color: "#3b82f6",
        fillColor: "#93c5fd",
        fillOpacity: 0.18,
        weight: 1,
      }).addTo(map);
    }
  }

  function toggleLiveTracking() {
    const btn = document.getElementById("toggle-live-track-btn");
    const readout = document.getElementById("route-live-readout");
    if (watchId !== null) {
      navigator.geolocation.clearWatch(watchId);
      watchId = null;
      btn.classList.remove("active");
      btn.textContent = "📡 Start Live Tracking";
      readout.textContent = "⏸ Live tracking paused";
      return;
    }
    if (!navigator.geolocation) {
      toastFn("Geolocation unavailable — click map or choose a city preset.");
      return;
    }
    btn.classList.add("active");
    btn.textContent = "🟢 Tracking Live… (Stop)";
    readout.textContent = "📡 Acquiring GPS signal…";
    watchId = navigator.geolocation.watchPosition(
      async (pos) => {
        origin = { lat: pos.coords.latitude, lon: pos.coords.longitude };
        ensureMap();
        updateUserMarker(origin.lat, origin.lon, pos.coords.accuracy);
        map.setView([origin.lat, origin.lon], 15);
        readout.textContent = `🟢 Live: ${origin.lat.toFixed(5)}, ${origin.lon.toFixed(5)} (±${Math.round(pos.coords.accuracy)}m)`;
        try {
          await window.VoxTelAPI.request("/api/emergency/track", {
            method: "POST",
            body: JSON.stringify({
              lat: origin.lat,
              lon: origin.lon,
              accuracy_m: pos.coords.accuracy,
              user_name: getUserFn()?.full_name || "User",
            }),
          });
        } catch (_) {}
      },
      () => {
        toastFn("GPS permission denied; use city preset or click the map.");
        watchId = null;
        btn.classList.remove("active");
        btn.textContent = "📡 Start Live Tracking";
        readout.textContent = "📍 Click map or pick city preset";
      },
      { enableHighAccuracy: true, maximumAge: 5000, timeout: 10000 }
    );
  }

  async function findRoute(destOverride = null) {
    ensureMap();
    const category = document.getElementById("route-category-select").value;
    const travel_mode = document.getElementById("route-mode-select").value;
    const langCode = getLangFn() || "en-IN";
    const readout = document.getElementById("route-live-readout");
    readout.textContent = "🧭 Calculating shortest & safest route…";

    try {
      const payload = {
        lat: origin.lat,
        lon: origin.lon,
        category,
        travel_mode,
        language_code: langCode,
        ...(destOverride || {}),
      };
      const data = await window.VoxTelAPI.request("/api/emergency/route", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      
      // Check if we got a fallback route
      if (data.routes && data.routes.length > 0 && data.routes[0].engine === "fallback_estimate") {
        readout.textContent = `⚠️ Using estimated route (routing service temporarily unavailable)`;
        toastFn("Routing service temporarily unavailable. Showing estimated direct route. Follow main roads and stay in populated areas.", "warning");
      } else if (data.routes && data.routes.length > 0 && data.routes[0].engine === "haversine_fallback") {
        readout.textContent = `⚠️ Using estimated direct path`;
        toastFn("Real-time routing unavailable. Follow main well-lit roads.", "warning");
      } else {
        readout.textContent = `✅ ${data.destination.name} (${data.poi_source === "live_osm" ? "Live OSM" : "Verified Est."})`;
      }
      
      lastRouteResult = data;
      renderRouteOnMap(data);
    } catch (err) {
      const errorMsg = err.message || "Unknown error";
      
      // Handle specific error codes
      if (errorMsg.includes("504") || errorMsg.includes("timeout")) {
        readout.textContent = `⚠️ Routing service timeout - using fallback`;
        toastFn("Routing service temporarily unavailable. Try again or use estimated route.", "warning");
      } else {
        readout.textContent = `❌ Route error: ${errorMsg}`;
        toastFn(`Routing failed: ${errorMsg}`, "error");
      }
      
      // Try to show at least basic information
      try {
        // Show destination marker even if routing failed
        if (map && poiLayer) {
          const destLat = origin.lat + 0.01;
          const destLon = origin.lon + 0.01;
          L.marker([destLat, destLon], {
            icon: L.icon({
              iconUrl: 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMzAiIGhlaWdodD0iNDAiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+PGNpcmNsZSBjeD0iMTUiIGN5PSIxNSIgcj0iMTAiIGZpbGw9IiNlZjQ0NDQiLz48L3N2Zz4=',
              iconSize: [30, 40],
              iconAnchor: [15, 40]
            })
          }).addTo(poiLayer).bindPopup("Emergency Destination<br/>Call 112 for assistance");
        }
      } catch (_) {}
    }
  }

  function renderRouteOnMap(data) {
    poiLayer.clearLayers();
    routeLayer.clearLayers();
    updateUserMarker(origin.lat, origin.lon, null);

    // Draw nearby emergency facility markers
    (data.nearby_pois || []).forEach((p) => {
      const isDest = p.name === data.destination?.name;
      const color =
        p.category === "police" ? "#4f46e5" : p.category === "fire" ? "#ea580c" : p.category === "safe_zone" ? "#059669" : "#dc2626";
      const icon = p.category === "police" ? "👮" : p.category === "fire" ? "🔥" : p.category === "safe_zone" ? "🛡️" : "🏥";
      L.circleMarker([p.lat, p.lon], {
        radius: isDest ? 11 : 7,
        fillColor: color,
        color: "#ffffff",
        weight: isDest ? 3 : 2,
        fillOpacity: 0.95,
      })
        .addTo(poiLayer)
        .bindPopup(
          `<strong>${icon} ${escapeHtml(p.name)}</strong><br/>${p.distance_km} km away · Call <strong>${escapeHtml(p.phone || "112")}</strong>`
        );
    });

    // Draw routes (safest highlighted in emerald, shortest in indigo)
    const bounds = L.latLngBounds([[origin.lat, origin.lon]]);
    (data.routes || []).forEach((r) => {
      const coords = r.coordinates || [];
      if (!coords.length) return;
      coords.forEach((pt) => bounds.extend(pt));
      const isSafest = r.id === data.safest_route_id;
      L.polyline(coords, {
        color: isSafest ? "#059669" : "#4f46e5",
        weight: isSafest ? 6 : 4,
        opacity: isSafest ? 0.92 : 0.72,
        dashArray: isSafest ? null : "8, 6",
      })
        .addTo(routeLayer)
        .bindPopup(`<strong>${escapeHtml(r.label)}</strong><br/>${r.distance_km} km · ${r.duration_min} min · Safety ${r.safety_score}/100`);
    });
    if (bounds.isValid()) map.fitBounds(bounds, { padding: [36, 36] });

    // Route option summary cards
    const summaryEl = document.getElementById("route-summary-cards");
    summaryEl.innerHTML = (data.routes || [])
      .map((r) => {
        const badge = r.id === data.safest_route_id ? "🛡️ SAFEST" : r.id === data.shortest_route_id ? "⚡ SHORTEST" : "ALT";
        return `
          <div class="route-option-card ${r.id === data.safest_route_id ? "safest" : "shortest"}" data-rid="${escapeHtml(r.id)}">
            <div class="route-option-top">
              <strong>${escapeHtml(r.label)}</strong>
              <span class="route-safety-pill">${badge} · ${r.safety_score}/100</span>
            </div>
            <div class="route-option-metrics">${r.distance_km} km · ~${r.duration_min} min (${escapeHtml(data.travel_mode)})</div>
            <div class="record-sub">${escapeHtml(r.safety_note)}</div>
          </div>`;
      })
      .join("");

    summaryEl.querySelectorAll(".route-option-card").forEach((card) => {
      card.addEventListener("click", () => {
        const chosen = (data.routes || []).find((x) => x.id === card.dataset.rid);
        if (chosen) renderSteps(chosen.steps || []);
      });
    });

    const primary = (data.routes || []).find((x) => x.id === data.safest_route_id) || data.routes?.[0];
    if (primary) renderSteps(primary.steps || []);

    // Nearby POIs list (clickable to re-route!)
    const poiBox = document.getElementById("nearby-pois-box");
    const poiList = document.getElementById("nearby-pois-list");
    poiBox.hidden = !(data.nearby_pois || []).length;
    poiList.innerHTML = (data.nearby_pois || [])
      .map(
        (p) => `
        <button type="button" class="poi-item-btn" data-lat="${p.lat}" data-lon="${p.lon}" data-name="${escapeHtml(p.name)}">
          <span>${escapeHtml(p.name)}</span>
          <strong class="mono">${p.distance_km} km</strong>
        </button>`
      )
      .join("");
    poiList.querySelectorAll(".poi-item-btn").forEach((btn) => {
      btn.addEventListener("click", () =>
        findRoute({
          dest_lat: Number(btn.dataset.lat),
          dest_lon: Number(btn.dataset.lon),
          dest_name: btn.dataset.name,
        })
      );
    });
  }

  function renderSteps(steps) {
    const card = document.getElementById("route-steps-card");
    const list = document.getElementById("route-steps-list");
    card.hidden = !steps.length;
    list.innerHTML = steps.map((s) => `<li>${escapeHtml(s)}</li>`).join("");
  }

  async function speakRoute() {
    if (!lastRouteResult) return;
    const text = lastRouteResult.voice_summary || lastRouteResult.voice_summary_en;
    const lang = getLangFn() || "en-IN";
    try {
      const tts = await window.VoxTelAPI.speakEmergency({ phrase_text: text, language_code: lang });
      window.VoxTelVoice.playReply(tts.audio_url, text, lang);
      toastFn("Speaking safest emergency route aloud…");
    } catch (_) {
      window.VoxTelVoice.playReply(null, text, lang);
    }
  }

  function init({ toast, getUser, getLang }) {
    toastFn = toast || toastFn;
    getUserFn = getUser || getUserFn;
    getLangFn = getLang || getLangFn;

    document.getElementById("toggle-live-track-btn").addEventListener("click", toggleLiveTracking);
    document.getElementById("find-route-btn").addEventListener("click", () => findRoute());
    document.getElementById("speak-route-btn").addEventListener("click", speakRoute);
    document.getElementById("route-category-select").addEventListener("change", () => findRoute());
    document.getElementById("route-mode-select").addEventListener("change", () => findRoute());
    document.getElementById("route-city-select").addEventListener("change", (e) => {
      const [la, lo] = e.target.value.split(",").map(Number);
      origin = { lat: la, lon: lo };
      ensureMap();
      map.setView([la, lo], 14);
      updateUserMarker(la, lo, null);
      findRoute();
    });
  }

  function onTabOpened() {
    ensureMap();
    if (!lastRouteResult) findRoute();
  }

  return { init, onTabOpened, findRoute };
})();
