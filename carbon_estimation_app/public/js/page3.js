document.addEventListener("DOMContentLoaded", () => {
  const urlParams = new URLSearchParams(window.location.search);
  const result = urlParams.get('result');
  const tableBody = document.querySelector('#results_table tbody');
  const pricingDiv = document.getElementById('pricing');

  if (!result) {
    frappe.msgprint("⚠️ No prediction result provided.");
    return;
  }

  try {
    const data = JSON.parse(decodeURIComponent(result));
    const areaHectares = (data.total_co2e_metric_tons / data.co2e_Mg_per_ha).toFixed(2);

    const row = `
      <tr>
        <td>${areaHectares}</td>
        <td>${data.agb_Mg_per_ha}</td>
        <td>${data.co2e_Mg_per_ha}</td>
        <td>${data.average_canopy_height}</td>
        <td>${data.average_ndvi}</td>
        <td>${data.deforestation_level}</td>
        <td>${(data.confidence * 100).toFixed(1)}%</td>
      </tr>
    `;
    tableBody.innerHTML = row;

    pricingDiv.innerHTML = `
      <strong>💰 Revenue Forecast (USD):</strong><br>
      🔹 Typical: $${data.revenue_forecasts_usd.typical.toLocaleString()}<br>
      🔹 Premium: $${data.revenue_forecasts_usd.premium.toLocaleString()}<br>
      🔹 Low: $${data.revenue_forecasts_usd.low.toLocaleString()}
    `;
  } catch (err) {
    frappe.msgprint("❌ Failed to parse prediction result.");
    console.error(err);
  }

  document.getElementById('cancel_btn').addEventListener('click', () => {
    window.location.href = '/';
  });
});
