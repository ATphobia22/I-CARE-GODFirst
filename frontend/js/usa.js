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
