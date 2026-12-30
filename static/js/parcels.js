const selector = id => document.getElementById(id);
const service = "/api/v1/parcels/regional-lookup";
function baseMap(container, center, zoom) {
  const map = L.map(container, {scrollWheelZoom:true}).setView(center, zoom);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom:19, attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }).addTo(map);
  const surveys = L.tileLayer("https://apsac.ap.gov.in/gisserver/rest/services/REVENUE/cadastral_ap_cache/MapServer/tile/{z}/{y}/{x}", {
    minZoom:7, maxNativeZoom:18, maxZoom:19, opacity:0.8, attribution:"Survey parcels: APSAC, Government of Andhra Pradesh"
  }).addTo(map);
  L.control.layers({}, {"Government survey parcels":surveys}, {collapsed:false}).addTo(map);
  const size = L.control({position:"topright"});
  size.onAdd = () => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "map-size";
    button.textContent = "Expand map";
    button.setAttribute("aria-expanded","false");
    L.DomEvent.disableClickPropagation(button);
    button.onclick = () => {
      const big = container.classList.toggle("expanded-map");
      button.textContent = big ? "Collapse map" : "Expand map";
      button.setAttribute("aria-expanded", String(big));
      map.invalidateSize();
    };
    return button;
  };
  size.addTo(map);
  return map;
}
export function appendParcelMap(row, parcel) {
  const parcels = [parcel, ...(parcel.additional || [])];
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = "View farm map · Survey " + parcels.map(p => p.survey).join(", ");
  const text = document.createElement("p");
  text.textContent = parcel.land_use + " · Farmer-confirmed pin · " + parcel.latitude + ", " + parcel.longitude;
  const container = document.createElement("div");
  container.className = "survey-map";
  details.append(summary,text,container);
  row.append(details);
  let map;
  details.ontoggle = () => {
    if (!details.open) return;
    if (!map) {
      const point = [parcel.latitude, parcel.longitude];
      map = baseMap(container, point, 16);
      const points = parcels.map(p => [p.latitude,p.longitude]);
      for (const [i,coords] of points.entries()) {
        const label = document.createElement("span");
        label.textContent = parcels[i].village + " · " + parcels[i].survey;
        L.circleMarker(coords).bindTooltip(label).addTo(map);
      }
      const ids = parcels.map(p=>p.regional_parcel_id).filter(Number.isSafeInteger);
      if (ids.length) {
        const params = new URLSearchParams({ids:ids.join(",")});
        fetch(service + "?" + params, {credentials:"omit", signal:AbortSignal.timeout(10000)})
          .then(r=>r.json()).then(data=>{
            if (data.features?.length) L.geoJSON(data).addTo(map);
          }).catch(()=>{ text.textContent += " · Official boundary temporarily unavailable."; });
      }
      if (points.length > 1) map.fitBounds(points,{padding:[20,20],maxZoom:16});
    }
    map.invalidateSize();
  };
}

export function setupParcelForm(api, run, dashboard) {
  const form = selector("parcel-form"), panel = selector("parcel-panel"), fields = form.elements;
  const status = selector("parcel-result");
  let map, pin, outline, regionalId, request = 0;
  function setPin(lat, lng, parcelId = null) {
    regionalId = parcelId;
    const position = [lat,lng];
    fields.latitude.value = lat.toFixed(6);
    fields.longitude.value = lng.toFixed(6);
    fields.confirmed.checked = false;
    if (pin) pin.setLatLng(position);
    else pin = L.circleMarker(position).addTo(map);
  }
  panel.ontoggle = () => {
    if (!panel.open) return;
    if (!map) {
      fetch("/api/v1/parcels/regional-villages").then(r=>r.json()).then(names=>{
        selector("regional-villages").replaceChildren(...names.map(name=>new Option(name)));
      }).catch(()=>{});
      map = baseMap(selector("parcel-map"), [16.2,80.5], 6);
      map.on("click", e => setPin(e.latlng.lat, e.latlng.lng));
    }
    map.invalidateSize();
  };
  for (const key of ["latitude","longitude"]) fields[key].onchange = () => {
    fields.confirmed.checked = false;
    if (![fields.latitude, fields.longitude].every(f => f.value && f.validity.valid)) return;
    const point = [fields.latitude.valueAsNumber,fields.longitude.valueAsNumber];
    setPin(...point);
    map.setView(point,16);
  };
  function clearSelection() {
    request++;
    regionalId = null;
    if (outline) { map.removeLayer(outline); outline = null; }
    if (pin) { map.removeLayer(pin); pin = null; }
    fields.latitude.value = fields.longitude.value = "";
    fields.confirmed.checked = false;
    status.textContent = "";
  }
  let lookupTimer;
  for (const key of ["district","mandal","village","survey"]) fields[key].oninput = () => {
    clearTimeout(lookupTimer);
    clearSelection();
    if (["district","mandal","village","survey"].every(k=>fields[k].value.trim()))
      lookupTimer = setTimeout(()=>selector("find-parcel").click(),650);
  };
  const target = selector("parcel-target");
  target.onchange = () => {
    fields.farm_name.disabled = Boolean(target.value);
    selector("farm-name-label").hidden = Boolean(target.value);
  };
  selector("find-parcel").onclick = async () => {
    clearSelection();
    const generation = request;
    const village = fields.village.value.trim(), survey = fields.survey.value.trim();
    if (!village || !survey) { status.textContent = "Enter a revenue village and survey number."; return; }
    const query = new URLSearchParams({district:fields.district.value, mandal:fields.mandal.value, village, survey});
    status.textContent = "Checking APCRDA survey parcels…";
    try {
      const response = await fetch(service + "?" + query, {signal:AbortSignal.timeout(15000),credentials:"omit"});
      const data = await response.json();
      if (generation !== request) return;
      if (!response.ok || !Array.isArray(data.features)) throw Error();
      if (data.coverage === false) {
        status.textContent = "Direct search covers indexed APCRDA villages in Guntur. Check the district, mandal and village spelling, or place a manual pin.";
        return;
      }
      status.textContent = data.features.length ? "Select a matching survey, check the boundary, then confirm the pin." :
        "No regional match. Check BhuNaksha and select your farm on the map.";
      for (const feature of data.features) {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = village + " · " + feature.properties.parcel_num;
        button.onclick = () => {
          if (outline) map.removeLayer(outline);
          outline = L.geoJSON(feature).addTo(map);
          map.fitBounds(outline.getBounds());
          const center = outline.getBounds().getCenter();
          setPin(center.lat,center.lng,feature.properties.objectid || feature.id);
        };
        status.append(button);
        if (data.features.length === 1) button.click();
      }
    } catch {
      if (generation === request) status.textContent = "Regional lookup unavailable. Check BhuNaksha and select your farm on the map.";
    }
  };
  form.onsubmit = event => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(form));
    if (regionalId) data.regional_parcel_id = regionalId;
    if (target.value) data.farm_id = Number(target.value);
    run(async () => {
      await api("parcels",{...data,latitude:Number(data.latitude),longitude:Number(data.longitude),confirmed:true});
      form.reset(); target.onchange(); clearSelection(); panel.open = false;
      await dashboard();
      selector("status").textContent = "Farm location submitted.";
    });
  };
}
