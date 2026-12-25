"use strict";

(() => {
  const byId = (id) => document.getElementById(id);
  const stateSelect = byId("state-select");
  const countyFilter = byId("county-filter");
  const countyList = byId("county-list");
  const countyStatus = byId("county-status");
  const grantForm = byId("grant-search");
  const grantKeyword = byId("grant-keyword");
  const grantStatus = byId("grant-status");
  const grantList = byId("grant-list");
  const sourceList = byId("source-list");
  let states = [];
  let counties = [];
  const stateAbbrByFips = {
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA",
    "08": "CO", "09": "CT", "10": "DE", "12": "FL", "13": "GA",
    "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA",
    "20": "KS", "21": "KY", "22": "LA", "23": "ME", "24": "MD",
    "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO",
    "30": "MT", "31": "NE", "32": "NV", "33": "NH", "34": "NJ",
    "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH",
    "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC",
    "46": "SD", "47": "TN", "48": "TX", "49": "UT", "50": "VT",
    "51": "VA", "53": "WA", "54": "WV", "55": "WI", "56": "WY"
  };

  async function getJson(path) {
    const response = await fetch(path, {
      method: "GET",
      headers: { Accept: "application/json" },
      credentials: "same-origin",
      cache: "no-store"
    });
    const payload = await response.json();
    if (!response.ok) {
      const message = payload?.error?.message || payload?.detail || `HTTP ${response.status}`;
      throw new Error(String(message));
    }
    return payload;
  }

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function addExternalLink(parent, label, url) {
    try {
      const parsed = new URL(url);
      if (parsed.protocol !== "https:" && parsed.protocol !== "http:") return;
      const link = element("a", "", label);
      link.href = parsed.href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      parent.append(link);
    } catch {
      parent.append(element("span", "", label));
    }
  }

  function setEmpty(target, message) {
    target.replaceChildren(element("div", "empty", message));
  }

  function selectedState() {
    return states.find((state) => state.state_fips === stateSelect.value);
  }

  function renderCounties() {
    const query = countyFilter.value.trim().toLocaleLowerCase();
    const visible = counties.filter((county) => {
      return county.name.toLocaleLowerCase().includes(query) ||
        county.geoid.includes(query) ||
        county.county_fips.includes(query);
    });
    countyList.replaceChildren();
    if (!visible.length) {
      setEmpty(countyList, counties.length ? "No counties match this filter." : "No county records are available.");
      return;
    }
    for (const county of visible) {
      const card = element("div", "item");
      card.append(element("strong", "", county.name));
      card.append(element("span", "meta", `County GEOID ${county.geoid} · County FIPS ${county.county_fips}`));
      countyList.append(card);
    }
  }

  async function loadSelectedState() {
    const state = selectedState();
    counties = [];
    countyFilter.value = "";
    if (!state) {
      countyStatus.textContent = "Select a state.";
      setEmpty(countyList, "No state selected.");
      return;
    }
    countyStatus.textContent = `Loading ${state.name} county geography…`;
    setEmpty(countyList, "Loading official county records…");
    let packageData = null;
    const packageCode = stateAbbrByFips[state.state_fips];
    if (packageCode) {
      try {
        packageData = await getJson("/api/usa/state/" + encodeURIComponent(packageCode) + "/package");
      } catch {
        packageData = null;
      }
    }
    try {
      const live = await getJson(`/api/usa/counties?state_fips=${encodeURIComponent(state.state_fips)}`);
      counties = live.items.map((county) => ({
        geoid: String(county.geoid),
        county_fips: String(county.county_fips),
        name: String(county.name)
      }));
      const snapshotNote = packageData
        ? ` · reference snapshot ${packageData.state.vintage} as of ${packageData.as_of}`
        : " · no checked-in state snapshot package is published";
      countyStatus.textContent = `${state.name}: ${counties.length} live Census TIGERweb county records · retrieved ${live.as_of}${snapshotNote}`;
      renderCounties();
      await loadSources(packageData?.sources || []);
    } catch (liveError) {
      if (packageData) {
        counties = packageData.counties.map((county) => ({
          geoid: String(county.geoid),
          county_fips: String(county.county_fips),
          name: String(county.name)
        }));
        countyStatus.textContent = `${state.name}: Census service unavailable; showing ${counties.length} county records from ${packageData.state.vintage} snapshot as of ${packageData.as_of}.`;
        renderCounties();
        await loadSources(packageData.sources);
      } else {
        countyStatus.textContent = `County data unavailable: ${liveError.message}`;
        setEmpty(countyList, "The official Census service could not be reached. Try again later.");
      }
    }
  }

  async function loadStates() {
    const payload = await getJson("/api/usa/states");
    states = payload.items.map((item) => ({
      name: String(item.name),
      state_fips: String(item.state_fips),
      geoid: String(item.geoid),
    })).sort((a, b) => a.name.localeCompare(b.name));
    stateSelect.replaceChildren();
    for (const state of states) {
      const option = element("option", "", state.name);
      option.value = state.state_fips;
      stateSelect.append(option);
    }
    stateSelect.disabled = false;
    stateSelect.value = states.find((state) => state.state_fips === "18")?.state_fips || states[0]?.state_fips || "";
    await loadSelectedState();
  }

  async function loadSources(stateSources = []) {
    try {
      const payload = await getJson("/api/usa/sources");
      const combined = [...payload.sources, ...stateSources];
      sourceList.replaceChildren();
      for (const source of combined) {
        const card = element("div", "item");
        const title = element("strong", "", source.name);
        card.append(title);
        card.append(element("span", "meta", source.purpose || "Official source reference"));
        if (source.refresh) card.append(element("p", "meta", `Refresh: ${source.refresh}`));
        const linkRow = element("p", "meta");
        addExternalLink(linkRow, source.url, source.url);
        card.append(linkRow);
        sourceList.append(card);
      }
      if (!combined.length) setEmpty(sourceList, "No source entries are available.");
    } catch (error) {
      setEmpty(sourceList, `Source registry unavailable: ${error.message}`);
    }
  }

  function grantField(item, names) {
    for (const name of names) {
      const value = item?.[name];
      if (typeof value === "string" || typeof value === "number") {
        const normalized = String(value).trim();
        if (normalized) return normalized;
      }
    }
    return "";
  }

  function renderGrants(payload) {
    const items = Array.isArray(payload.items) ? payload.items : [];
    grantList.replaceChildren();
    if (!items.length) {
      setEmpty(grantList, "No opportunities matched this keyword and status filter.");
      return;
    }
    for (const item of items) {
      const card = element("div", "item");
      const title = grantField(item, ["title", "oppTitle", "opportunityTitle", "opportunityName"]);
      card.append(element("strong", "", title || "Untitled opportunity"));
      const agency = grantField(item, ["agencyName", "agency", "agencyCode"]);
      const number = grantField(item, ["oppNumber", "opportunityNumber", "number", "id"]);
      const close = grantField(item, ["closeDate", "closingDate", "closeDateString"]);
      const open = grantField(item, ["openDate", "postedDate", "createdDate"]);
      const details = [agency && `Agency: ${agency}`, number && `Opportunity: ${number}`, open && `Posted: ${open}`, close && `Close: ${close}`].filter(Boolean);
      card.append(element("span", "meta", details.join(" · ") || "Review the official opportunity record for details."));
      const url = grantField(item, ["url", "opportunityUrl", "link"]);
      const linkRow = element("p", "meta");
      addExternalLink(linkRow, "Open official Grants.gov search", url || "https://www.grants.gov/search-grants");
      card.append(linkRow);
      grantList.append(card);
    }
  }


  const lighthouseStateFilter = byId("lighthouse-state-filter");
  const lighthouseVerdictFilter = byId("lighthouse-verdict-filter");
  const lighthouseStatus = byId("lighthouse-status");
  const lighthouseList = byId("lighthouse-list");
  const lighthouseMapContainer = byId("lighthouse-map");
  let lighthouseMap = null;
  let lighthousePoints = [];

  function lighthouseVerdictType(verdict) {
    const normalized = String(verdict || "").trim().toLocaleLowerCase();
    if (normalized.startsWith("positive")) return "positive";
    if (normalized.startsWith("negative")) return "negative";
    return "unclassified";
  }

  function lighthouseFeatureCollection(points) {
    return {
      type: "FeatureCollection",
      features: points.map((point) => ({
        type: "Feature",
        geometry: {
          type: "Point",
          coordinates: [point.longitude, point.latitude]
        },
        properties: {
          candidate_id: point.candidate_id,
          name: point.name,
          address: point.address,
          locality: point.locality,
          state: point.state,
          verdict_type: point.verdict_type,
          net_verdict: point.net_verdict || "No verdict",
          lighthouse_score: point.lighthouse_score,
          net_score: point.net_score,
          assessment_as_of: point.assessment_as_of || "Unknown",
          assessment_status: point.assessment_status,
          verification_status: point.verification_status,
          geocode_precision: point.geocode_precision
        }
      }))
    };
  }

  function lighthousePopup(feature, coordinates) {
    const properties = feature.properties || {};
    const root = element("div", "lighthouse-popup");
    root.append(element("strong", "", properties.name || "Unnamed business"));
    root.append(element("p", "meta", [properties.address, properties.locality].filter(Boolean).join(" · ")));
    root.append(element(
      "p",
      "meta",
      `Lighthouse score: ${properties.lighthouse_score ?? "not recorded"}/100 · Net: ${properties.net_score ?? "not recorded"}/100 · ${properties.net_verdict}`
    ));
    root.append(element(
      "p",
      "meta",
      `Assessment vintage: ${properties.assessment_as_of} · ${properties.assessment_status}`
    ));
    root.append(element(
      "p",
      "meta",
      `Location precision: ${properties.geocode_precision} · ${properties.verification_status}`
    ));
    root.append(element(
      "p",
      "meta",
      "Editorial assessment of the public offer, not a review of the owner. Location is a secondary geocoding candidate."
    ));
    return new maplibregl.Popup({ closeButton: true, closeOnClick: true })
      .setLngLat(coordinates)
      .setDOMContent(root);
  }

  function renderLighthouseList(points) {
    lighthouseList.replaceChildren();
    if (!points.length) {
      setEmpty(lighthouseList, "No business scorecards match these filters.");
      return;
    }
    for (const point of points) {
      const card = element("div", "item lighthouse-card");
      const details = element("div", "");
      details.append(element("strong", "", point.name));
      details.append(element("span", "meta", point.locality));
      details.append(element(
        "span",
        "meta",
        `Lighthouse ${point.lighthouse_score ?? "—"}/100 · ${point.net_verdict || "No verdict"} · ${point.assessment_as_of || "Vintage unknown"}`
      ));
      details.append(element(
        "span",
        "meta",
        `${point.geocode_precision} location · ${point.verification_status}`
      ));
      card.append(details);
      const zoomButton = element("button", "", "Locate");
      zoomButton.type = "button";
      zoomButton.disabled = !lighthouseMap;
      zoomButton.addEventListener("click", () => {
        if (lighthouseMap) {
          lighthouseMap.flyTo({
            center: [point.longitude, point.latitude],
            zoom: 15,
            essential: true
          });
        }
      });
      card.append(zoomButton);
      lighthouseList.append(card);
    }
  }

  function updateLighthouseMap() {
    const stateCode = lighthouseStateFilter.value;
    const verdictType = lighthouseVerdictFilter.value;
    const visible = lighthousePoints.filter((point) => {
      return (!stateCode || point.state === stateCode) &&
        (!verdictType || point.verdict_type === verdictType);
    });
    renderLighthouseList(visible);
    lighthouseStatus.textContent =
      `${visible.length} of ${lighthousePoints.length} historical business scorecards shown. Locations are geocoded candidates, not independently verified provider records.`;
    if (!lighthouseMap) return;
    const source = lighthouseMap.getSource("lighthouse-points");
    if (!source) return;
    source.setData(lighthouseFeatureCollection(visible));
    if (visible.length) {
      const bounds = new maplibregl.LngLatBounds();
      for (const point of visible) bounds.extend([point.longitude, point.latitude]);
      lighthouseMap.fitBounds(bounds, { padding: 48, maxZoom: 11, duration: 500 });
    }
  }

  async function loadLighthouseMap() {
    if (!lighthouseMapContainer || !lighthouseStateFilter || !lighthouseVerdictFilter) return;
    try {
      const [ledger, assessments] = await Promise.all([
        getJson("/api/usa/research/ledger"),
        getJson("/api/lighthouse/assessments?limit=100")
      ]);
      const assessmentByName = new Map(
        assessments.items.map((item) => [item.name.toLocaleLowerCase(), item])
      );
      lighthousePoints = (ledger.entity_discoveries || []).flatMap((candidate) => {
        const assessmentName = String(candidate.assessment_name || candidate.name || "");
        const assessment = assessmentByName.get(assessmentName.toLocaleLowerCase());
        const latitude = Number(candidate.latitude);
        const longitude = Number(candidate.longitude);
        if (!assessment || !Number.isFinite(latitude) || !Number.isFinite(longitude)) return [];
        return [{
          ...candidate,
          ...assessment,
          name: assessment.name,
          state: assessment.state || String(candidate.locality || "").split(",").at(-1)?.trim(),
          latitude,
          longitude,
          verdict_type: lighthouseVerdictType(assessment.net_verdict)
        }];
      });
      const stateCodes = [...new Set(lighthousePoints.map((point) => point.state).filter(Boolean))].sort();
      lighthouseStateFilter.replaceChildren(element("option", "", "All states"));
      lighthouseStateFilter.value = "";
      for (const code of stateCodes) {
        const option = element("option", "", code);
        option.value = code;
        lighthouseStateFilter.append(option);
      }
      if (!lighthousePoints.length) {
        lighthouseStatus.textContent = "No geocoded Lighthouse Test scorecards are available.";
        setEmpty(lighthouseList, "No geocoded business scorecards are registered.");
        return;
      }
      if (!window.maplibregl) {
        lighthouseStatus.textContent = "Map library unavailable; showing the geocoded location list.";
        renderLighthouseList(lighthousePoints);
        return;
      }
      lighthouseMap = new maplibregl.Map({
        container: lighthouseMapContainer,
        center: [-87.8, 38.0],
        zoom: 7,
        style: {
          version: 8,
          sources: {
            openstreetmap: {
              type: "raster",
              tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
              tileSize: 256,
              attribution: "© OpenStreetMap contributors"
            }
          },
          layers: [
            { id: "openstreetmap-raster", type: "raster", source: "openstreetmap" }
          ]
        },
        attributionControl: true
      });
      lighthouseMap.addControl(new maplibregl.NavigationControl(), "top-right");
      lighthouseMap.on("load", () => {
        lighthouseMap.addSource("lighthouse-points", {
          type: "geojson",
          data: lighthouseFeatureCollection(lighthousePoints)
        });
        lighthouseMap.addLayer({
          id: "lighthouse-points",
          type: "circle",
          source: "lighthouse-points",
          paint: {
            "circle-radius": 8,
            "circle-color": [
              "match",
              ["get", "verdict_type"],
              "positive", "#18804b",
              "negative", "#b54735",
              "#68766d"
            ],
            "circle-stroke-color": "#ffffff",
            "circle-stroke-width": 2
          }
        });
        lighthouseMap.on("click", "lighthouse-points", (event) => {
          const feature = event.features && event.features[0];
          if (!feature) return;
          lighthousePopup(feature, feature.geometry.coordinates).addTo(lighthouseMap);
        });
        lighthouseMap.on("mouseenter", "lighthouse-points", () => {
          lighthouseMap.getCanvas().style.cursor = "pointer";
        });
        lighthouseMap.on("mouseleave", "lighthouse-points", () => {
          lighthouseMap.getCanvas().style.cursor = "";
        });
        updateLighthouseMap();
      });
      lighthouseMap.on("error", () => {
        lighthouseStatus.textContent = "The map tiles or map service could not be loaded; the location list remains available.";
      });
      lighthouseStateFilter.addEventListener("change", updateLighthouseMap);
      lighthouseVerdictFilter.addEventListener("change", updateLighthouseMap);
      renderLighthouseList(lighthousePoints);
    } catch (error) {
      lighthouseStatus.textContent = `Lighthouse registry unavailable: ${error.message}`;
      setEmpty(lighthouseList, "Could not load the registered Lighthouse Test scorecards and geocoded locations.");
    }
  }

  grantForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const keyword = grantKeyword.value.trim();
    if (keyword.length < 2) {
      grantStatus.textContent = "Enter at least two characters.";
      return;
    }
    grantStatus.textContent = "Searching Grants.gov…";
    setEmpty(grantList, "Searching official federal funding records…");
    try {
      const payload = await getJson(`/api/usa/funding/search?keyword=${encodeURIComponent(keyword)}&rows=25`);
      grantStatus.textContent = `${payload.total} matching records · retrieved ${payload.as_of}`;
      renderGrants(payload);
      if (payload.eligibility_notice) {
        grantList.append(element("div", "notice", payload.eligibility_notice));
      }
    } catch (error) {
      grantStatus.textContent = `Funding search failed: ${error.message}`;
      setEmpty(grantList, "Grants.gov is temporarily unavailable. Retry later.");
    }
  });

  stateSelect.addEventListener("change", () => {
    loadSelectedState();
  });
  countyFilter.addEventListener("input", renderCounties);

  async function initialize() {
    try {
      const health = await getJson("/health");
      byId("api-status").textContent = `API connected · ${health.status || "healthy"}`;
    } catch (error) {
      byId("api-status").textContent = `API unavailable · ${error.message}`;
    }
    await loadSources();
    await loadLighthouseMap();
    try {
      await loadStates();
    } catch (error) {
      stateSelect.disabled = true;
      countyStatus.textContent = `State geography unavailable: ${error.message}`;
      setEmpty(countyList, "The Census geography API is unavailable.");
    }
  }

  initialize();
})();
