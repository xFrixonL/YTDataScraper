# 📦 YTDataScraper

**YTDataScraper** es una herramienta de automatización avanzada diseñada para extraer, filtrar y enriquecer información de canales de YouTube. Utiliza **Playwright** para una navegación web asíncrona de alto rendimiento y **Llama 3 (vía Groq)** para transformar datos crudos en perfiles corporativos de nivel B2B.

---

## 🚀 Características Principales

* **Validación Jerárquica:** Ahorra tiempo detectando canales inexistentes (`No encontrada`) o sin contenido (`Sin videos`) antes de procesar.
* **Filtro de Recencia Inteligente:** Evalúa los últimos 3 videos de cada canal para determinar si la cuenta está activa según una `FECHA_LIMITE` personalizada.
* **Enriquecimiento con IA (Groq):** Genera descripciones ejecutivas (350-450 caracteres) redactadas en tercera persona, integrando el nombre de la marca de forma orgánica.
* **Detección de País:** Extrae el código ISO-3166 (Alpha-3) basado en la información legal del canal.
* **Persistencia de Datos:** Lectura y escritura directa en archivos Excel con guardado parcial cada 3 registros para evitar pérdida de progreso.

---

## 🛠️ Requisitos Previos

Antes de comenzar, asegúrate de tener instalado:
* Python 3.8 o superior.
* Una API Key de [Groq Cloud](https://console.groq.com/).

---

## 🔧 Instalación y Configuración

1.  **Clonar el repositorio:**
    ```bash
    git clone [https://github.com/tu-usuario/YTDataScraper.git](https://github.com/tu-usuario/YTDataScraper.git)
    cd YTDataScraper
    ```

2.  **Instalar dependencias:**
    ```bash
    pip install pandas playwright openai python-dotenv openpyxl
    ```

3.  **Instalar el navegador de Playwright:**
    ```bash
    playwright install chromium
    ```

4.  **Variables de entorno:**
    Crea un archivo llamado `.env` en la raíz del proyecto y añade tu clave:
    ```env
    GROQ_API_KEY=tu_api_key_aqui
    ```

---

## 📖 Uso del Script

1.  Prepara un archivo de entrada llamado `ejemplo.xlsx` que contenga al menos las columnas `url` (link del canal) y `name` (nombre del canal).
2.  Ejecuta el programa:
    ```bash
    python main.py
    ```
3.  El sistema generará un archivo `resultado_ejemplo.xlsx` con el análisis completo.

---

## 🧠 Flujo de Trabajo (Pipeline)

El script sigue un proceso lógico estricto para maximizar la eficiencia:

1.  **Fase 1 (About):** Navega a la sección de información para validar si el canal existe (evita errores 404/Páginas no encontradas).
2.  **Fase 2 (Videos):** Accede a la pestaña de videos. Si no hay contenido público, se marca como `Sin videos`.
3.  **Fase 3 (Recencia):** Analiza los metadatos de los últimos 3 videos. Si el más reciente es anterior a la fecha límite, se marca como `Inactiva`.
4.  **Fase 4 (IA):** Solo si el canal supera todos los filtros, envía el contexto a Llama 3 para redactar la descripción institucional y extraer el país.

**YTDataScraper** - *Optimización de prospección digital y análisis de mercado.*