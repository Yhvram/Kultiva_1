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
  text.textContent = "Confirmed pin · " + parcel.latitude + ", " + parcel.longitude;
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
  let directory, loading;
  const normalized = s => String(s || "").toLowerCase().replace(/\((?:og|ct)\)|\burban\b/g,"").replace(/[^a-z0-9]/g,"");
  function localityKey(name) {
    const key = normalized(name);
    return ({thadepalle:"tadepalli",tadepalle:"tadepalli",etukuru:"etukur",thullur:"thulluru",tulluru:"thulluru"})[key] || key;
  }
  function populate(field, values, prompt) {
    field.replaceChildren(new Option(prompt,""), ...values.map(name=>new Option(name,name)));
    field.disabled = !values.length;
  }
  function listMandals() {
    populate(fields.mandal,Object.keys(directory?.[fields.district.value] || {}),"Select mandal");
    listVillages();
  }
  function listVillages() {
    populate(fields.village,directory?.[fields.district.value]?.[fields.mandal.value] || [],"Select revenue village");
  }
  async function loadDirectory() {
    if (!loading) loading = fetch("/static/data/ap-localities.json").then(r=>{
      if (!r.ok) throw Error();
      return r.json();
    }).then(data=>{ directory = data; listMandals(); }).catch(error=>{ loading = null; throw error; });
    return loading;
  }
  function placeFromRecord(record) {
    // Historical district names may differ after AP reorganisation. Use an unambiguous mandal/village pair.
    const candidates = [];
    for (const [district,mandals] of Object.entries(directory)) {
      for (const [mandal,villages] of Object.entries(mandals)) {
        const oldMandal = localityKey(record.m_name);
        if (localityKey(mandal) !== oldMandal && !(oldMandal === "guntur" && ["Guntur East","Guntur West"].includes(mandal))) continue;
        for (const village of villages) if (localityKey(village) === localityKey(record.v_name))
          candidates.push({district,mandal,village});
      }
    }
    const sameDistrict = candidates.filter(c=>normalized(c.district)===normalized(record.d_name));
    return sameDistrict.length === 1 ? sameDistrict[0] : candidates.length === 1 ? candidates[0] : null;
  }
  async function pickAt(lat,lng) {
    clearTimeout(lookupTimer);
    clearSelection();
    setPin(lat,lng);
    const generation = request;
    status.textContent = "Checking the survey at this point…";
    try {
      await loadDirectory();
      const {surveyAt} = await import("./survey-pick.js");
      const matches = await surveyAt(lat,lng,AbortSignal.timeout(12000));
      if (generation !== request) return;
      if (!matches.length) {
        status.textContent = "No indexed survey at this point. Check the localities and survey number before confirming the manual pin.";
        return;
      }
      function apply(feature) {
        const r = feature.properties, place = placeFromRecord(r);
        if (outline) map.removeLayer(outline);
        outline = L.geoJSON(feature).addTo(map);
        fields.survey.value = String(r.parcel_num);
        fields.district.value = place?.district || "";
        listMandals();
        if (place) {
          fields.mandal.value = place.mandal;
          listVillages();
          fields.village.value = place.village;
        }
        fields.confirmed.checked = false;
        status.textContent = place ? "Survey selected. Check the details and confirm the location." :
          "Survey selected. Match the recorded locality to the current directory: " + [r.d_name,r.m_name,r.v_name].filter(Boolean).join(", ");
      }
      if (matches.length === 1) apply(matches[0]);
      else {
        status.textContent = "Choose the survey at this point: ";
        for (const feature of matches) {
          const button = document.createElement("button");
          button.type = "button"; button.textContent = String(feature.properties.parcel_num);
          button.onclick = () => apply(feature); status.append(button);
        }
      }
    } catch {
      if (generation === request) status.textContent = "Survey layer unavailable. Check the details before confirming the manual pin.";
    }
  }
  panel.ontoggle = () => {
    if (!panel.open) return;
    loadDirectory().catch(()=>{ status.textContent = "Directory unavailable. Reopen to retry."; });
    if (!map) {
      map = baseMap(selector("parcel-map"), [16.2,80.5], 6);
      map.on("click", e => pickAt(e.latlng.lat, e.latlng.lng));
    }
    map.invalidateSize();
  };
  for (const key of ["latitude","longitude"]) fields[key].onchange = () => {
    clearTimeout(lookupTimer);
    request++;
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
  let lookupTimer, tileDirectory;
  for (const key of ["district","mandal","village","survey"]) fields[key].oninput = () => {
    clearTimeout(lookupTimer);
    if (key === "district") listMandals();
    if (key === "mandal") listVillages();
    if (key === "district" || key === "mandal" || key === "village") fields.survey.value = "";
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
    status.textContent = "Checking mapped survey parcels…";
    try {
      let features = [], regional = false;
      try {
        const response = await fetch(service + "?" + query, {signal:AbortSignal.timeout(12000), credentials:"omit"});
        if (response.ok) features = (await response.json()).features || [];
        regional = features.length > 0;
      } catch { /* Fall back to the cadastral tile index. */ }
      if (generation !== request) return;
      if (!regional) {
        if (!tileDirectory) {
          const response = await fetch("/static/data/ap-survey-tiles.json");
          if (!response.ok) throw Error();
          tileDirectory = await response.json();
        }
        const sameLocality = record => {
          const place = placeFromRecord(record);
          return place?.district === fields.district.value && place.mandal === fields.mandal.value && place.village === village;
        };
        const tiles = new Map();
        for (const [d_name,m_name,v_name,locations] of tileDirectory) {
          if (localityKey(v_name) !== localityKey(village) || !sameLocality({d_name,m_name,v_name})) continue;
          for (const xy of locations) tiles.set(xy.join(","),xy);
        }
        if (tiles.size) {
          const {surveyByNumber} = await import("./survey-pick.js");
          features = await surveyByNumber([...tiles.values()],survey,sameLocality,AbortSignal.timeout(30000));
        }
      }
      if (generation !== request) return;
      status.textContent = features.length ? "Select a matching survey, check the boundary, then confirm the pin." :
        "No regional match. Check BhuNaksha and select your farm on the map.";
      for (const feature of features) {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = village + " · " + feature.properties.parcel_num;
        button.onclick = () => {
          if (outline) map.removeLayer(outline);
          outline = L.geoJSON(feature).addTo(map);
          map.fitBounds(outline.getBounds());
          const center = outline.getLayers()[0].getCenter();
          setPin(center.lat,center.lng,regional ? feature.properties.objectid || feature.id : null);
        };
        status.append(button);
        if (features.length === 1) button.click();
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
      form.reset(); listMandals(); target.onchange(); clearSelection(); panel.open = false;
      await dashboard();
      selector("status").textContent = "Farm location submitted.";
    });
  };
}
