
Para conectar un modelo que descargaste para llama.cpp y usarlo de forma local en OpenCode Desktop, debes seguir dos pasos esenciales: iniciar el servidor de llama.cpp en tu máquina y luego configurar OpenCode mediante su archivo de configuración para que se enlace a él. [1, 2]
-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## Paso 1: Iniciar el servidor local de llama.cpp

Antes de abrir OpenCode, necesitas exponer el modelo como una API compatible con OpenAI usando el binario llama-server (incluido en las herramientas de llama.cpp): [3, 4]

1. Abre tu terminal o consola de comandos.
2. Ejecuta el comando para levantar el servidor apuntando al archivo del modelo .gguf que has descargado:

   ./llama-server -m /ruta/a/tu/modelo.gguf -c 4096 --port 8080

   (Asegúrate de cambiar /ruta/a/tu/modelo.gguf por la ubicación real de tu archivo). [5, 6]

---

## Paso 2: Configurar OpenCode Desktop

OpenCode busca los modelos y proveedores locales leyendo el archivo opencode.json ubicado en tu directorio de usuario. [1, 7]

1. Localiza el archivo de configuración:

* En Windows, se encuentra en la ruta:
  C:\Usuarios\TuUsuario\.config\opencode\opencode.json (o a veces dentro de .qwen u .opencode según tu versión de instalación).
  * En macOS / Linux, se encuentra en:
    ~/.config/opencode/opencode.json
    (Si el archivo o las carpetas no existen, créalos manualmente). [7, 8]

2. Edita el archivo opencode.json y añade tu proveedor personalizado compatible con OpenAI:

   {
     "$schema": "https://opencode.ai/config.json",
     "provider": {
       "llama-cpp-local": {
         "npm": "@ai-sdk/openai-compatible",
         "name": "Llama.cpp (Local)",
         "options": {
           "baseURL": "http://127.0.0"
         },
         "models": {
           "mi-modelo-local": {
             "name": "Mi Modelo GGUF"
           }
         }
       }
     },
     "model": "llama-cpp-local/mi-modelo-local"
   }

* baseURL: Debe coincidir con la IP y el puerto donde corre tu llama-server (por defecto http://127.0.0).
  * models: El identificador interno (ej. mi-modelo-local) y el nombre que quieres ver en la interfaz. [2, 3, 4, 7]

3. Guarda el archivo y abre (o reinicia) OpenCode Desktop. [2]

A partir de este momento, en la sección de Gestionar modelos o usando el comando /models en la interfaz de OpenCode, podrás seleccionar tu modelo local para empezar a programar con total privacidad. [2, 9]
---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

Si te encuentras con algún problema durante el proceso, indícame:

* 
* ¿Qué sistema operativo estás utilizando?
* ¿Estás ejecutando llama.cpp mediante la consola directa o usando alguna app intermediaria como LM Studio u Ollama? [1, 10]
* 

[1] [https://www.youtube.com](https://www.youtube.com/watch?v=9CngWDfMwKc)
[2] [https://www.youtube.com](https://www.youtube.com/watch?v=K-lybrJuIB8)
[3] [https://opencode.ai](https://opencode.ai/docs/providers/)
[4] [https://forums.developer.nvidia.com](https://translate.google.com/translate?u=https://forums.developer.nvidia.com/t/opencode-with-llama-cpp-lama-server-and-or-vllm/357711&hl=es&sl=en&tl=es&client=sge)
[5] [https://www.youtube.com](https://www.youtube.com/watch?v=fkxXgdZdxv8)
[6] [https://aayushgarg.dev](https://translate.google.com/translate?u=https://aayushgarg.dev/posts/2026-03-29-local-llm-opencode/&hl=es&sl=en&tl=es&client=sge)
[7] [https://www.youtube.com](https://www.youtube.com/watch?v=d38_pBOYjFk&t=26)
[8] [https://pub.towardsai.net](https://pub.towardsai.net/build-local-ai-coding-agent-llama-cpp-826a8357b510)
[9] [https://github.com](https://github.com/groxaxo/opencode-local-setup)
[10] [https://github.com](https://github.com/groxaxo/opencode-local-setup)



Excelente, ya tienes todo el backend configurado con un script .bat muy optimizado para ese Qwen3.6 MoE, incluyendo el soporte multimodal (mmproj).
Como encontraste el archivo opencode.jsonc (que acepta comentarios y tiene exactamente la estructura base), solo debes expandirlo para enlazarlo con tu servidor de llama-server.exe. Dado que no especificaste puerto en tu .bat, llama-server corre por defecto en el puerto 8080.
Modifica tu archivo opencode.jsonc para que quede exactamente de la siguiente manera:

{
  "$schema": "https://opencode.ai/config.json",
  "provider": {
    "llama-cpp-local": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "Llama.cpp Local",
      "options": {
        "baseURL": "http://127.0.0"
      },
      "models": {
        "qwen-35b-moe": {
          "name": "Qwen 3.6 35B MoE",
          "capabilities": {
            "vision": true
          }
        }
      }
    }
  },
  "model": "llama-cpp-local/qwen-35b-moe"
  // Nota: Si usas OpenCode para autocompletado de código (FIM),
  // puedes agregar la propiedad "fimModel" aquí abajo si lo deseas.
}

## Detalles clave de esta configuración:

* "baseURL": "http://127.0.0": Apunta a tu instancia activa del .bat. El subdirectorio /v1 es crucial para que OpenCode reconozca el formato OpenAI.
* "vision": true: Esta propiedad dentro de capabilities le avisa a OpenCode Desktop que el modelo acepta imágenes, desbloqueando el botón de adjuntar archivos en la interfaz de chat para que aproveches tu mmproj-BF16.gguf.
* "model": Establece este modelo como el predeterminado al abrir la aplicación.

## Pasos finales:

1. Guarda los cambios en tu archivo opencode.jsonc.
2. Asegúrate de tener ejecutándose tu script .bat (debe decir que el servidor está escuchando en el puerto 8080).
3. Abre o reinicia OpenCode Desktop.

---

Si quieres ajustar algo más, dime:

* ¿Quieres configurar este modelo también para el autocompletado en tiempo real (inline completion) o solo lo usarás para el chat/visión?
* ¿Te arrojó algún error de conexión OpenCode al intentar enviar el primer mensaje?
