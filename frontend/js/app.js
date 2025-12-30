document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('paymentForm');
    const fileInput = document.getElementById('comprobante');
    const fileText = document.getElementById('fileText');
    const statusMessage = document.getElementById('statusMessage');

    // Botón 1: Analizar
    const submitBtn = document.querySelector('.btn-submit');
    const btnText = document.getElementById('btnText');
    const btnSpinner = document.getElementById('btnSpinner');

    // Resultados OCR + Botón 2
    const ocrResultContainer = document.getElementById('ocrResultContainer');
    const ocrDataDisplay = document.getElementById('ocrDataDisplay');
    const btnVerifyBank = document.getElementById('btnVerifyBank');
    const btnVerifyText = document.getElementById('btnVerifyText');
    const btnVerifySpinner = document.getElementById('btnVerifySpinner');

    // Resultados Banco
    const bankResultContainer = document.getElementById('bankResultContainer');

    // Variables para guardar estado entre pasos
    let currentPaymentData = null;

    // Manejar selección de archivo para mostrar nombre
    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            fileText.textContent = e.target.files[0].name;
            fileText.style.color = '#4f46e5';
            fileText.style.fontWeight = '600';
            // Resetear UI si cambian el archivo
            resetResults();
        } else {
            fileText.textContent = 'Arrastra tu comprobante aquí o haz clic para seleccionar';
            fileText.style.color = '#6b7280';
            fileText.style.fontWeight = 'normal';
        }
    });

    // -------------------------------------------------------------
    // PASO 1: Procesar Imagen (Solo OCR)
    // -------------------------------------------------------------
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        resetResults();

        // 1. Validaciones básicas Frontend
        if (!fileInput.files[0]) {
            showStatus('Por favor, selecciona una imagen del comprobante.', 'error');
            return;
        }

        // Construir cedula_rif
        const tipoDoc = document.getElementById('tipo_documento').value;
        const numDoc = document.getElementById('numero_documento').value;
        if (!tipoDoc || !numDoc) {
            showStatus('Por favor, completa la Cédula o RIF.', 'error');
            return;
        }
        const cedulaRif = `${tipoDoc}-${numDoc}`;

        // Construir teléfono
        const codOperadora = document.getElementById('codigo_operadora').value;
        const numTelefono = document.getElementById('telefono_pagador').value;
        if (!codOperadora || !numTelefono || numTelefono.length !== 7) {
            showStatus('Por favor, completa el Teléfono del Pagador (7 dígitos).', 'error');
            return;
        }
        const telefonoPagador = `58${codOperadora.substring(1)}${numTelefono}`;

        // Preparar UI para carga
        setLoading(true, submitBtn, btnText, btnSpinner, 'Analizando...');

        const formData = new FormData(form);
        formData.append('cedula_rif', cedulaRif);
        formData.append('telefono_pagador', telefonoPagador);

        try {
            // Enviar a Backend (Solo OCR)
            const response = await fetch('/process-image', {
                method: 'POST',
                body: formData
            });

            const result = await response.json();

            if (response.ok) {
                // Guardar datos para paso 2
                currentPaymentData = {
                    cedula_rif: result.data.usuario_data.cedula_rif,
                    telefono_pagador: result.data.usuario_data.telefono_pagador,
                    banco_emisor: result.data.usuario_data.banco_declarado,
                    monto: result.data.pago_data.monto,
                    referencia: result.data.pago_data.referencia,
                    base_name: result.base_name // Guardar nombre base del archivo
                };

                // Si monto o referencia no se detectaron, usar valores seguros/alertar
                if (currentPaymentData.monto === "No detectado") currentPaymentData.monto = 0.0;
                if (currentPaymentData.referencia === "No detectada") currentPaymentData.referencia = "";

                // Limpiar referencia y monto de caracteres no numéricos si es necesario
                if (typeof currentPaymentData.monto === 'string') {
                    // Intento básico de limpieza, el backend ya debería haberlo hecho mejor
                    currentPaymentData.monto = parseFloat(currentPaymentData.monto.replace(/[^\d.]/g, '')) || 0.0;
                }

                displayOcrResults(result.data.pago_data);
                showStatus('Imagen analizada correctamente. Verifica los datos y pulsa "Verificar en Banco".', 'success');
            } else {
                const msg = result.detail || "Error al procesar imagen";
                showStatus(`❌ Error: ${msg}`, 'error');
            }

        } catch (error) {
            console.error('Error de red:', error);
            showStatus('❌ Error de conexión con el servidor.', 'error');
        } finally {
            setLoading(false, submitBtn, btnText, btnSpinner, 'Analizar Comprobante');
        }
    });

    // -------------------------------------------------------------
    // PASO 2: Verificar en Banco (Lukapay)
    // -------------------------------------------------------------
    btnVerifyBank.addEventListener('click', async () => {
        if (!currentPaymentData) return;

        setLoading(true, btnVerifyBank, btnVerifyText, btnVerifySpinner, 'Verificando en Banco...');
        bankResultContainer.innerHTML = '';
        bankResultContainer.classList.add('hidden');

        try {
            const response = await fetch('/verify-bank', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(currentPaymentData)
            });

            const luka = await response.json();

            // Mostrar resultado Lukapay
            let lukaHtml = '';
            if (luka.codigo === "00") {
                lukaHtml = `
                    <div style="background: #ecfdf5; padding: 15px; border-radius: 8px; border: 1px solid #10b981; text-align: center;">
                        <h3 style="color: #059669; margin-bottom: 10px;">✅ Transacción Aprobada</h3>
                        <p><strong>Mensaje:</strong> ${luka.mensaje}</p>
                        <p><strong>Referencia Banco:</strong> ${luka.referencia}</p>
                    </div>
                `;
            } else {
                lukaHtml = `
                    <div style="background: #fef2f2; padding: 15px; border-radius: 8px; border: 1px solid #ef4444; text-align: center;">
                        <h3 style="color: #b91c1c; margin-bottom: 10px;">❌ Transacción Rechazada / Error</h3>
                        <p><strong>Código:</strong> ${luka.codigo || 'Error'}</p>
                        <p><strong>Mensaje:</strong> ${luka.mensaje || JSON.stringify(luka)}</p>
                    </div>
                `;
            }

            bankResultContainer.innerHTML = lukaHtml;
            bankResultContainer.classList.remove('hidden');

        } catch (error) {
            console.error('Error verificando:', error);
            showStatus('❌ Error al conectar con el servicio de verificación.', 'error');
        } finally {
            setLoading(false, btnVerifyBank, btnVerifyText, btnVerifySpinner, 'Verificar en Banco');
        }
    });

    // Helpers
    function displayOcrResults(data) {
        const banco = data.banco || '<span style="color:#ef4444">No detectado</span>';
        const ref = data.referencia || '<span style="color:#ef4444">No detectada</span>';
        const monto = data.monto || '<span style="color:#ef4444">No detectado</span>';

        ocrDataDisplay.innerHTML = `
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 10px;">
                <div><strong>Banco Detectado:</strong><br>${banco}</div>
                <div><strong>Referencia:</strong><br>${ref}</div>
                <div><strong>Monto:</strong><br>${monto}</div>
            </div>
            <small style="color: #666;">* Si los datos son incorrectos, por favor verifica la imagen o intenta nuevamente.</small>
        `;
        ocrResultContainer.classList.remove('hidden');
    }

    function resetResults() {
        ocrResultContainer.classList.add('hidden');
        bankResultContainer.classList.add('hidden');
        bankResultContainer.innerHTML = '';
        currentPaymentData = null;
        statusMessage.style.display = 'none';
    }

    function showStatus(message, type) {
        statusMessage.style.display = 'block';
        statusMessage.innerHTML = message;
        statusMessage.classList.remove('status-success', 'status-error');
        if (type === 'success') {
            statusMessage.classList.add('status-success');
        } else {
            statusMessage.classList.add('status-error');
        }
    }

    function setLoading(isLoading, btn, textElem, spinnerElem, loadingText) {
        btn.disabled = isLoading;
        if (isLoading) {
            spinnerElem.classList.remove('hidden');
            // Guardar texto original si es necesario, o pasar como param
            if (!btn.dataset.originalText) btn.dataset.originalText = textElem.textContent;
            textElem.textContent = loadingText;
        } else {
            spinnerElem.classList.add('hidden');
            textElem.textContent = btn.dataset.originalText || textElem.textContent;
        }
    }

    // Botones Header
    const btnBack = document.getElementById('btnBack');
    const btnClose = document.getElementById('btnClose');

    btnBack.addEventListener('click', () => {
        // "Retroceso": Reinicia el formulario o recarga la página
        if (confirm("¿Desea volver al inicio y limpiar el formulario?")) {
            window.location.reload();
        }
    });

    btnClose.addEventListener('click', () => {
        // "Cerrar y Salir": Intenta cerrar la ventana
        if (confirm("¿Seguro que desea salir?")) {
            window.close();
            // Fallback por si window.close() es bloqueado por el navegador
            document.body.innerHTML = "<div style='display:flex; justify-content:center; align-items:center; height:100vh; background:#f3f4f6;'><h1>Aplicación Cerrada. Puede cerrar esta pestaña.</h1></div>";
        }
    });
});
