import json
import asyncio
import pandas as pd
import re
import os
from datetime import datetime
from dotenv import load_dotenv
from openai import OpenAI
from playwright.async_api import async_playwright

# --- CONFIGURACIÓN ---
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
client = OpenAI(api_key=GROQ_API_KEY, base_url="https://api.groq.com/openai/v1")

EXCEL_ENTRADA = "ejemplo.xlsx"
EXCEL_SALIDA = "resultado_ejemplo.xlsx"
FECHA_LIMITE = datetime(2026, 2, 1)

def limpiar_texto_sucio(texto):
    """Elimina hashtags, links y menciones para no confundir a la IA."""
    if not texto: return ""
    texto = re.sub(r'[#@]\w+', '', texto)
    texto = re.sub(r'http\S+|www\.\S+', '', texto)
    return " ".join(texto.split())

async def procesar_con_groq(nombre, info_contexto, contexto_videos):
    """Genera perfil corporativo integrando el nombre de la marca de forma orgánica."""
    contexto_str = "\n".join([f"- {v[:300]}" for v in contexto_videos if v])
    
    prompt = f"""
    Redacta una descripción corporativa técnica y profesional para un directorio B2B.
    
    ENTIDAD: {nombre} 
    CONTEXTO (Bio/Ubicación): {info_contexto} 
    CONTENIDO RECIENTE (Úsalo solo para inferir el rubro): {contexto_str}
    
    REGLAS DE ORO:
    1. IDENTIDAD: Debes mencionar el nombre "{nombre}" dentro de la descripción de forma natural.
    2. PERSONA: Redacción en TERCERA PERSONA.
    3. LONGITUD: Estrictamente entre 350 y 450 caracteres.
    4. ESTILO: Prosa continua y fluida. Evita frases cortas y secas.
    5. ENFOQUE: Define la actividad global. NO menciones videos específicos o eventos temporales.
    6. PROHIBICIONES: No digas "este canal de YouTube", ni uses hashtags o links.
    7. PAÍS: ISO-3166 ALPHA-3. Si es entidad regional o no hay país claro, usa "POR DEFINIR".
    8. IDIOMA: Español.

    ENTREGA JSON:
    {{
      "pais": "ISO-3166-1 ALPHA-3 o POR DEFINIR",
      "descripcion": "Descripción ejecutiva que incluya el nombre de la entidad aquí."
    }}
    """
    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": "Redactor senior de perfiles corporativos institucionales."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3, 
            response_format={ "type": "json_object" }
        )
        return json.loads(response.choices[0].message.content)
    except: return None

def limpiar_fecha_yt(texto_fecha):
    meses = {'ene': 1, 'feb': 2, 'mar': 3, 'abr': 4, 'may': 5, 'jun': 6, 'jul': 7, 'ago': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dic': 12,
             'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12}
    try:
        texto = texto_fecha.lower().replace(',', '')
        partes = re.findall(r'(\d+|[a-z]{3,})', texto)
        dia, mes_num, anio = None, None, None
        for p in partes:
            if p.isdigit():
                val = int(p)
                if 2010 <= val <= 2027: anio = val
                elif dia is None: dia = val
            elif p[:3] in meses: mes_num = meses[p[:3]]
        if all([dia, mes_num, anio]): return datetime(anio, mes_num, dia)
    except: return None
    return None

async def ejecutar_youtube():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        df = pd.read_excel(EXCEL_ENTRADA)
        
        for col in ['pais', 'eliminar', 'descripción', 'observaciones']:
            df[col] = df[col].astype(object)

        for i, row in df.iterrows():
            ahora = datetime.now().strftime("[%H:%M:%S]")
            url_canal = str(row['url']).strip().rstrip('/')
            print(f"{ahora} [{i+1}/{len(df)}] Analizando: {url_canal}")
            
            page = await context.new_page()
            try:
                # --- PASO 1: VERIFICAR EXISTENCIA (ABOUT) ---
                response = await page.goto(f"{url_canal}/about", timeout=60000, wait_until="domcontentloaded")
                contenido_about = await page.content()
                
                if "Esta página no se encuentra disponible" in contenido_about or response.status == 404:
                    df.at[i, 'eliminar'] = "SI"
                    df.at[i, 'observaciones'] = "No encontrada"
                    print(f"      [!] Canal inexistente. Marcado como No encontrada.")
                    await page.close()
                    continue

                # Si existe, extraemos la bio base
                desc_canal = ""
                try: 
                    raw_bio = await page.locator("#description-container span.yt-core-attributed-string").first.inner_text()
                    desc_canal = limpiar_texto_sucio(raw_bio)
                except: pass

                pais_raw = "No detectado"
                try:
                    pais_row = page.locator("tr.description-item").filter(has=page.locator("yt-icon[icon='privacy_public']"))
                    if await pais_row.count() > 0:
                        pais_raw = await pais_row.locator("td").last.inner_text()
                except: pass

                # --- PASO 2: VERIFICAR CONTENIDO (VIDEOS) ---
                await page.goto(f"{url_canal}/videos", timeout=60000, wait_until="domcontentloaded")
                await page.wait_for_timeout(1500) # Tiempo mínimo para que cargue el grid de videos
                
                contenido_videos = await page.content()
                video_links = page.locator("a#video-title-link")
                v_count = await video_links.count()

                # Si la pestaña de videos falla o no tiene links de video
                if "Esta página no se encuentra disponible" in contenido_videos or v_count == 0:
                    df.at[i, 'eliminar'] = "SI"
                    df.at[i, 'observaciones'] = "Sin videos"
                    print(f"      [!] Canal existe pero no tiene videos. Marcado como Sin videos.")
                    await page.close()
                    continue

                # --- PASO 3: PROCESAR VIDEOS SI EXISTEN ---
                contexto_videos, fecha_mas_reciente, cuenta_activa = [], None, False

                for j in range(min(3, v_count)):
                    titulo = await video_links.nth(j).inner_text()
                    await video_links.nth(j).click()
                    
                    try:
                        await page.wait_for_selector("#description-inline-expander", timeout=5000)
                        await page.evaluate("document.querySelector('#description-inline-expander').click()")
                        
                        info_spans = await page.locator("#info span").all_inner_texts()
                        fecha_texto = next((s for s in info_spans if any(str(y) in s for y in range(2010, 2027))), "")
                        fecha_obj = limpiar_fecha_yt(fecha_texto)
                        
                        if fecha_obj:
                            if fecha_mas_reciente is None or fecha_obj > fecha_mas_reciente: fecha_mas_reciente = fecha_obj
                            if fecha_obj >= FECHA_LIMITE: cuenta_activa = True
                        
                        raw_v_desc = await page.locator("#expanded span.yt-core-attributed-string").first.inner_text()
                        contexto_videos.append(f"V{j+1}: {titulo} | Desc: {limpiar_texto_sucio(raw_v_desc)[:200]}")
                    except: pass
                    await page.go_back()

                # --- PASO 4: IA Y GUARDADO ---
                if cuenta_activa:
                    df.at[i, 'eliminar'] = "NO"
                    res_ia = await procesar_con_groq(row['name'], f"PAÍS HTML: {pais_raw} | BIO: {desc_canal}", contexto_videos)
                    if res_ia:
                        df.at[i, 'pais'] = res_ia.get('pais', 'POR DEFINIR').upper()
                        df.at[i, 'descripción'] = res_ia.get('descripcion', "")
                    df.at[i, 'observaciones'] = ""
                else:
                    df.at[i, 'eliminar'] = "SI"
                    f_str = fecha_mas_reciente.strftime("%d-%m-%Y") if fecha_mas_reciente else "Desconocida"
                    df.at[i, 'observaciones'] = f"Inactiva (Último video: {f_str})"

            except Exception as e:
                df.at[i, 'eliminar'], df.at[i, 'observaciones'] = "SI", "Error carga"

            await page.close()
            if i % 3 == 0: df.to_excel(EXCEL_SALIDA, index=False)

        await browser.close()
        df.to_excel(EXCEL_SALIDA, index=False)
        print(f"\n{datetime.now().strftime('[%H:%M:%S]')} --- PROCESO COMPLETADO ---")

if __name__ == "__main__":
    asyncio.run(ejecutar_youtube())