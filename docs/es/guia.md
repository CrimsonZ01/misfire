# Cómo se usa Misfire

[English](../en/guide.md) | [Volver a la portada](../../README.es.md)

## Antes de empezar

Necesitas [Claude Code](https://code.claude.com/docs/es/overview) y Python 3.9 o posterior. No hay que instalar nada más.

Guarda el material del curso en una carpeta, con una subcarpeta por módulo que empiece por su número:

```text
mi-curso/
├── material/
│   ├── 01_Recursos compartidos/
│   │   ├── 01_Listar recursos.md     el texto de la sección y, al final, tu writeup
│   │   ├── 02_Leer archivos.md
│   │   └── 99_Walkthrough.md         opcional
│   ├── 02_Tickets/
│   └── Cheatsheets/
│       └── 01_Recursos.md            opcional
└── apuntes.md                        si no existe, lo crea Misfire
```

Si lo tienes organizado de otra forma, `setup` permite cambiar las reglas. Un módulo sin writeup, walkthrough o cheatsheet también vale.

## 1. Instálalo

Desde una terminal:

```bash
claude plugin install misfire --marketplace CrimsonZ01/misfire
```

Si tu versión no conoce `--marketplace`, son dos pasos:

```bash
claude plugin marketplace add CrimsonZ01/misfire
claude plugin install misfire@misfire
```

En la aplicación de escritorio, el comando `/plugin` no está disponible. Ve a **Customize → Plugins → Add → Add marketplace**, elige añadirlo
desde un repositorio, escribe `CrimsonZ01/misfire` e instala Misfire. Anthropic explica [cada paso](https://support.claude.com/en/articles/13837440-use-plugins-in-claude), en inglés.

Los comandos aparecen en las sesiones que abras a partir de entonces. Para actualizarlo desde una terminal: `claude plugin update misfire@misfire`.

## 2. Crea el cuaderno

Abre Claude Code en la carpeta del curso y ejecuta `/misfire:setup`. Te pregunta el archivo de apuntes, la carpeta del material, cuántos
módulos hay y el idioma. Después enseña lo que ha encontrado en el primer módulo, con la línea en la que empieza tu writeup, para que lo corrijas.

Solo se hace una vez. Crea `apuntes.md` con una leyenda de placeholders, y `.misfire/` con sus ajustes, copias y registros.

## 3. Redacta un módulo

```text
/misfire:write 1
```

Claude lee todos los archivos del módulo y escribe apuntes que valen para cualquier objetivo: técnicas, requisitos, comandos completos,
resultado esperado, cadena de ataque, ruido y limpieza. Los datos del laboratorio se quedan fuera y las alternativas van a un anexo.

Te dice qué faltaba en el material, dónde se contradicen las fuentes y qué comandos no ha ejecutado nadie.

## 4. Audítalo

```text
/misfire:audit 1
```

Hazlo en una conversación nueva, para que quien audita no recuerde haberlo escrito. El programa comprueba, un agente de solo lectura
compara los apuntes con el material, Claude corrige lo que encuentran y el programa decide si el módulo se puede cerrar.

Si se queda abierto, dice por qué. Un módulo abierto con una lista clara es un buen resultado. Al final tienes un informe:

![Avisos en el informe](../img/findings-es.png)

Al terminar el último módulo, `/misfire:audit all full` los repasa todos.

## Si ya tienes apuntes

| Tienes | Usa |
|---|---|
| Un diario del laboratorio, con direcciones, usuarios y flags reales | `/misfire:clean 1`, módulo a módulo |
| `USER`, `USERNAME` y `USR` para lo mismo | `/misfire:placeholders`. Te enseña los cambios y espera tu aprobación |
| Buenos apuntes que ahora no quieres auditar | Pide que los proteja sin auditar. El informe dirá que no se auditaron |

## Las opciones de tus propias herramientas

Misfire trae las opciones de 298 herramientas, casi todas recogidas en Kali 2026.3. Las tuyas pueden tener otras versiones. Para comparar con ellas:

1. Pide a Claude la lista de herramientas de tus apuntes, o ejecuta `misfire.py tools --output tools.txt`.
2. Copia `tools.txt` y [collect_help.py](../../plugin/scripts/collect_help.py) al equipo que tiene las herramientas y ejecuta
   `python3 collect_help.py --tools tools.txt -o help.json`. Solo le pide la ayuda a cada herramienta.
3. Guarda `help.json` en `.misfire/help/`. Desde entonces manda sobre la que viene incluida.

Para módulos de PowerShell, usa [collect-cmdlets.ps1](../../plugin/scripts/collect-cmdlets.ps1).

## El comprobador por separado

Es un programa de Python sin dependencias y no necesita a Claude. Desde una copia de este repositorio:

```bash
python plugin/scripts/misfire.py init --document apuntes.md --modules 12 --language es
python plugin/scripts/misfire.py check
python plugin/scripts/misfire.py check --summary
python plugin/scripts/misfire.py report
```

`check` termina con 1 cuando hay algo que arreglar, así que también sirve en integración continua.
