# Videos de la web

1. **Guion:** `guiones/GUIONES.md` y un `.json` por guion con sus planos y prompts.
2. **Blender:** `blender/primera_compra.py` construye la escena y renderiza los fotogramas clave en `frames/`.
3. **OpenRouter:** `generar.py` envía esos fotogramas a un modelo de video.

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --python blender\primera_compra.py -- salida claves
python generar.py modelos
python generar.py plan guiones\primera_compra.json
```

`crear` cobra en la cuenta de OpenRouter: exige `--max-usd` y la clave en `OPENROUTER_API_KEY`. No guardes la clave en el repositorio.
Esta carpeta no se publica en la web (`.vercelignore`). `salida/` no se sube a git.
