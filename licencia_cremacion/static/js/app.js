document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.issue-form').forEach((form) => {
    form.addEventListener('submit', (event) => {
      if (!window.confirm('¿Confirmas que revisaste el expediente y deseas aprobar y expedir la(s) licencia(s)?')) {
        event.preventDefault();
      }
    });
  });

  document.querySelectorAll('input[type="file"]').forEach((input) => {
    input.addEventListener('change', () => {
      if (input.files.length && input.files[0].size > 10 * 1024 * 1024) {
        window.alert('El archivo supera el límite de 10 MB. Selecciona un PDF más liviano.');
        input.value = '';
      }
    });
  });

  const selector = document.getElementById('licencias-selector');
  if (selector) {
    const checkboxes = Array.from(selector.querySelectorAll('input[type="checkbox"]'));
    const panels = Array.from(document.querySelectorAll('.license-extra-panel'));
    const hintBox = document.getElementById('chained-hint');
    const hintBody = document.getElementById('chained-hint-body');

    const updateLicenciasUI = (changedInput) => {
      if (changedInput && changedInput.checked) {
        if (changedInput.value === 'INHUMACION') {
          checkboxes.forEach((cb) => {
            if (cb.value !== 'INHUMACION') cb.checked = false;
          });
        } else {
          const inh = checkboxes.find((cb) => cb.value === 'INHUMACION');
          if (inh && inh.checked) inh.checked = false;
        }
      }

      const active = new Set(checkboxes.filter((cb) => cb.checked).map((cb) => cb.value));
      panels.forEach((panel) => {
        const code = panel.getAttribute('data-panel');
        panel.style.display = active.has(code) ? 'block' : 'none';
      });

      if (hintBox && hintBody) {
        const suggestions = [];
        if (active.has('EXHUMACION') && !active.has('TRASLADO_RESTOS') && !active.has('CREMACION')) {
          suggestions.push('Seleccionaste Licencia de Exhumación: si necesitas trasladar o cremar los restos exhumados, puedes marcar también "Licencia de traslado de restos" o "Licencia de cremación de restos" en esta misma solicitud.');
        }
        if (active.has('CREMACION') && !active.has('TRASLADO_CENIZAS')) {
          suggestions.push('Seleccionaste Licencia de Cremación de restos: si requieres trasladar las cenizas, puedes marcar también "Licencia de traslado de cenizas" para obtener ambas licencias juntas.');
        }
        if (suggestions.length > 0) {
          hintBody.textContent = suggestions.join(' ');
          hintBox.style.display = 'flex';
        } else {
          hintBox.style.display = 'none';
        }
      }
    };

    checkboxes.forEach((cb) => {
      cb.addEventListener('change', () => updateLicenciasUI(cb));
    });
    updateLicenciasUI(null);
  }
});
