# Plataforma Interactiva de Consultas Normativas

Prototipo web ejecutable con FastAPI, SQLite FTS5 y conexión opcional a OpenAI. No es un servicio oficial de la UNAH.

## Ejecutar

1. Instalar Python 3.10 o superior.
2. En esta carpeta ejecutar `python -m pip install -r requirements.txt`.
3. Opcional: configurar la variable de entorno `OPENAI_API_KEY` con una clave válida. También se admite `OPENAI_MODEL` (por defecto `gpt-4o-mini`; confirmar disponibilidad en su cuenta).
4. Ejecutar `uvicorn app:app --reload`.
5. Abrir `http://127.0.0.1:8000`.

Sin clave de IA, la aplicación permite cargar archivos, buscarlos y mostrar fragmentos, pero no produce análisis generativo.

## Alcance y seguridad

- Acepta PDF con texto, DOCX y TXT, hasta 15 MB. No incluye OCR para documentos escaneados.
- La búsqueda es lexical (FTS5); aún no incluye embeddings, jerarquía normativa ni verificación automática de vigencia.
- **No publicar este prototipo directamente en internet:** la carga de documentos carece de autenticación, no hay rate limiting, antivirus, cuotas, aislamiento multiusuario ni gestión de secretos. Incorporar antes de despliegue.
- No introducir expedientes personales o datos sensibles en esta versión. Si se configura OpenAI, se envían fragmentos de documentos y preguntas a su API.
- El acceso mixto con cuentas e historial, analizador de conflictos y generador de solicitudes están previstos para una siguiente fase, no implementados todavía.
