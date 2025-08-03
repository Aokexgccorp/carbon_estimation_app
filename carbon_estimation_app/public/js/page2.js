// Parse URL parameters
const urlParams = new URLSearchParams(window.location.search);
const lat = parseFloat(urlParams.get('lat')) || 0;
const lon = parseFloat(urlParams.get('lon')) || 0;
const country = urlParams.get('country');
const region = urlParams.get('region');
const projectId = urlParams.get('project');
const product = urlParams.get('product');
let areaSqMeters = 0;
let areaHectares = parseFloat(urlParams.get('area_ha')) || 0;

document.addEventListener("DOMContentLoaded", () => {
  const coordDisplay = document.getElementById('coord_display');

  // Display location info
  if (lat && lon && country && region) {
    coordDisplay.innerHTML = `
      📍 <strong>Location Focus:</strong> ${region}, ${country}<br>
      Latitude: ${lat} | Longitude: ${lon}
    `;
  }

  // Show preloaded area (from URL)
  if (areaHectares && !isNaN(areaHectares)) {
    coordDisplay.innerHTML += `<br><strong>🧮 Area:</strong> ${areaHectares} ha`;
  }

  // Initialize Leaflet map
  const map = L.map('map').setView([lat, lon], 7);
  L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
    attribution: 'Tiles © Esri — Source: Esri, Maxar',
    maxZoom: 20
  }).addTo(map);

  // Marker
  L.marker([lat, lon]).addTo(map).bindPopup(`${region}, ${country}`).openPopup();

  // Drawing layer
  const drawnItems = new L.FeatureGroup().addTo(map);
  const drawControl = new L.Control.Draw({
    edit: {
      featureGroup: drawnItems,
      remove: true
    },
    draw: {
      polygon: {
        allowIntersection: false,
        showArea: true,
        shapeOptions: { color: '#3388ff' },
        drawError: {
          color: '#e1e100',
          message: 'Polygon cannot self-intersect'
        }
      },
      rectangle: false,
      circle: false,
      marker: false,
      polyline: false
    }
  });
  map.addControl(drawControl);

  // Handle drawn polygon and calculate area
  map.on(L.Draw.Event.CREATED, (e) => {
    drawnItems.clearLayers();
    drawnItems.addLayer(e.layer);

    const geojson = drawnItems.toGeoJSON();

    areaSqMeters = turf.area(geojson);
    areaHectares = (areaSqMeters / 10000).toFixed(2);

    console.log("🗺️ GeoJSON:", geojson);
    console.log("📐 Area m²:", areaSqMeters);
    console.log("📏 Area ha:", areaHectares);

    if (!isNaN(areaHectares)) {
      // Remove previous area line if present
      coordDisplay.innerHTML = coordDisplay.innerHTML.replace(/<br><strong>🧮 Area:.*?<\/strong>.*?ha/, '');
      coordDisplay.innerHTML += `<br><strong>🧮 Area:</strong> ${areaHectares} ha`;
    } else {
      console.warn("⚠️ Area could not be calculated. Invalid geometry?");
      frappe.msgprint("Polygon area could not be calculated.");
    }
  });

  // Load country boundaries
  if (country) {
    const geojsonUrl = `/countries/${country.toLowerCase()}.geojson`;
    let regionLayer;
    let regionToOpen;

    fetch(geojsonUrl)
      .then(res => {
        if (!res.ok) throw new Error(`GeoJSON not found: ${res.status}`);
        return res.json();
      })
      .then(geojson => {
        regionLayer = L.geoJSON(geojson, {
          style: feature => {
            const isRegion = feature.properties?.NAME_1?.trim().toLowerCase() === region?.trim().toLowerCase();
            return {
              color: isRegion ? '#FF0000' : '#3388ff',
              weight: isRegion ? 3 : 1.5,
              opacity: 1,
              fill: false
            };
          },
          onEachFeature: (feature, layer) => {
            const name = feature.properties?.NAME_1;
            if (name) {
              layer.bindPopup(name);
              if (name.trim().toLowerCase() === region?.trim().toLowerCase()) {
                map.fitBounds(layer.getBounds());
                regionToOpen = layer;
              }
            }
          }
        });

        regionLayer.addTo(map);

        if (regionToOpen && map.hasLayer(regionToOpen)) {
          try {
            regionToOpen.openPopup();
          } catch (e) {
            console.warn("⚠️ Could not open popup:", e);
          }
        }
      })
      .catch(err => console.error("❌ Error loading GeoJSON:", err));
  }

  // "Next" button logic
  document.getElementById('next_btn').addEventListener('click', () => {
    if (!projectId || drawnItems.getLayers().length === 0) {
      frappe.msgprint('Please draw a polygon before continuing.');
      return;
    }

    const geojson = drawnItems.toGeoJSON();
    const geometry = geojson.features[0]?.geometry;

    if (!geometry || geometry.type !== "Polygon") {
      frappe.msgprint('Invalid polygon format.');
      return;
    }

    const payload = {
     coordinates: geometry,
     area: areaSqMeters,  // still in m²
     project_id: projectId,
     country: country,
     product: product
    };

    frappe.call({
      method: 'carbon_estimation_app.www.api.page2.save_polygon',
      args: payload,
      callback: (r) => {
        if (r.message?.status === 'success') {
          const encodedResult = encodeURIComponent(JSON.stringify(r.message.sagemaker_result.prediction));
          const encodedGeom = encodeURIComponent(JSON.stringify(r.message.geometry));
          const vbiomass_cal = encodeURIComponent(JSON.stringify(r.message.biomass_cal));
          //const redirectUrl = `/page3?project=${projectId}&result=${encodedResult}&geometry=${encodedGeom}&lat=${lat}&lon=${lon}&country=${country}&region=${region}&biomas${vbiomass_cal}`;
          const redirectUrl = `/page3?project=${projectId}&result=${encodedResult}&geometry=${encodedGeom}&lat=${lat}&lon=${lon}&country=${country}&region=${region}&area_ha=${areaHectares}&biomas=${vbiomass_cal}`;


          frappe.msgprint('✅ Polygon saved.');
          window.location.href = redirectUrl;
        } else {
          frappe.msgprint('❌ Failed to save polygon.');
          console.error(r.message);
        }
      },
      error: (err) => {
        console.error("❌ Submission error:", err);
        frappe.msgprint('Submission failed.');
      }
    });
  });

  // Cancel button
  document.getElementById('cancel_btn').addEventListener('click', () => {
    window.location.href = '/';
  });
});
