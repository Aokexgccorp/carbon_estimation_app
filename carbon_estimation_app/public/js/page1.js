frappe.ready(function () {
  const countrySelect = $('#country');
  const regionSelect = $('#region');
  const productSelect = $('#product');
  const regionInfo = $('#region_info');
  const continueBtn = $('#continue_btn');

  // Disable continue until all fields are filled
  continueBtn.prop('disabled', true);

  // Utility to validate form
  function validateForm() {
    const projectName = $('#project_name').val().trim();
    const country = countrySelect.val();
    const region = regionSelect.val();
    const product = productSelect.val();
    const isValid = projectName && country && region && product;
    continueBtn.prop('disabled', !isValid);
  }

  // Populate countries
  const countries = ['Uganda', 'Kenya', 'Mozambique', 'Lesotho'];

  countries.forEach(c => countrySelect.append(new Option(c, c)));

  // On country change
  countrySelect.on('change', () => {
    const selectedCountry = countrySelect.val();

    // Reset dependent fields
    regionSelect.empty().append(new Option('Loading...', ''));
    productSelect.empty().append(new Option('Loading...', '')).prop('disabled', true);
    regionInfo.html('');
    validateForm();

    // Load regions
    frappe.call({
      method: 'carbon_estimation_app.www.api.page1.get_regions',
      args: { country: selectedCountry },
      callback: (r) => {
        regionSelect.empty().append(new Option('Select region', ''));
        (r.message || []).forEach(region => {
          regionSelect.append(new Option(region, region));
        });
      }
    });

    // Load items for selected country
    frappe.call({
      method: 'carbon_estimation_app.www.api.page1.get_project_item',
      args: { country_of_origin: selectedCountry },
      callback: (res) => {
        const items = res.message || [];
        productSelect.empty().append(new Option('Select product', ''));
        items.forEach(item => {
          productSelect.append(new Option(item, item));
        });
        productSelect.prop('disabled', items.length === 0);
        validateForm();
      }
    });
  });

  // On region change
  regionSelect.on('change', () => {
    const country = countrySelect.val();
    const region = regionSelect.val();
    if (!country || !region) return;

    frappe.call({
      method: 'carbon_estimation_app.www.api.page1.get_region_info',
      args: { country, region },
      callback: (r) => {
        regionInfo.html(r.message || 'No region information available.');
      }
    });
    validateForm();
  });

  // On product change
  productSelect.on('change', () => {
    validateForm();
  });

  // Also validate when typing project name
  $('#project_name').on('input', validateForm);
  // On continue
  continueBtn.on('click', () => {
    const data = {
      project_name: $('#project_name').val().trim(),
      country: countrySelect.val(),
      region: regionSelect.val(),
      product: productSelect.val()
    };

    frappe.call({
      method: 'carbon_estimation_app.www.api.page1.create_project',
      args: data,
      callback: (r) => {
        if (r.message && r.message.project_id) {
          const { project_id, country, region, coordinates } = r.message;
          const { lat = '', lon = '' } = coordinates || {};
          const query = new URLSearchParams({ project: project_id, country, region, lat, lon, product: data.product }).toString();
          window.location.href = `/page2?${query}`;
        } else {
          frappe.msgprint('Failed to create project.');
        }
      }
    });
  });

  // Cancel
  $('#cancel_btn').on('click', () => {
    window.location.href = '/';
  });

  // Populate project names dropdown
  frappe.call({
    method: 'carbon_estimation_app.www.api.page1.get_project_names',
    callback: function (response) {
      if (response.message) {
        const projectInput = document.getElementById('project_name');
        const parent = projectInput.parentNode;
        const select = document.createElement('select');
        select.id = 'project_name';
        select.className = 'form-control';
        const placeholder = document.createElement('option');
        placeholder.text = 'Select Project';
        placeholder.value = '';
        select.appendChild(placeholder);
        response.message.forEach(name => {
          const opt = document.createElement('option');
          opt.text = name;
          opt.value = name;
          select.appendChild(opt);
        });
        parent.replaceChild(select, projectInput);
        $('#project_name').on('change', validateForm);
      }
    }
  });
});
