# Cómo funciona

[English](../en/how-it-works.md) | [Volver a la portada](../../README.es.md)

Cuando le pides a un modelo de lenguaje que audite los apuntes que ha escrito, los vuelve a leer y dice que están bien. Misfire reparte la
auditoría entre tres partes que no se pueden tapar entre sí.

| Quién | Qué hace | Qué no puede hacer |
|---|---|---|
| **Un programa** | Compara cada comando con las opciones reales de su herramienta, busca nombres del laboratorio y placeholders sin definir, y cierra los módulos | Entender si una explicación es verdad |
| **Un agente revisor** | Lee los apuntes junto al material e informa de lo que falta, está mal o es peligroso | Editar nada. Solo tiene herramientas de lectura y búsqueda |
| **Tú** | Apruebas las excepciones y cualquier cambio en un módulo cerrado | |

Claude redacta y corrige, pero no decide cuándo está terminado un módulo.

## Qué comprueba el programa

| Grupo | Ejemplos |
|---|---|
| Comandos | Una opción, un subcomando, un módulo o un argumento que no existe. Una opción de una versión antigua que ahora se ignora sin avisar, o que se acepta y ya no hace nada. Una limpieza que borra el objeto entero |
| Respaldo | Un comando que nadie ha ejecutado y que ninguna ayuda respalda, presentado como seguro |
| Placeholders | Usados sin definir, definidos dos veces o mal al rellenarlos: `DC=<DOMAIN_DN>` queda como `DC=DC=north` |
| Nombres del laboratorio | Direcciones, hashes, dominios, flags y cualquier nombre que tú o Claude hayáis marcado como del laboratorio, también dentro de `<...>` |
| Formato | Bloques de código sin cerrar, guiones largos en lugar de guiones, caracteres invisibles, tablas rotas |
| Cobertura | Un archivo del material, o una parte, que no ha acabado en ningún sitio |
| Módulos cerrados | Un módulo cerrado cuyo texto ha cambiado |

Entiende Bash, cmd y PowerShell lo suficiente para saber qué palabra es una opción de qué herramienta, también con tuberías, `sudo`,
`proxychains`, comandos anidados y variables. Nunca ejecuta nada.

### De dónde salen las opciones

- **Kali 2026.3**: la ayuda de 266 herramientas y órdenes de Linux, y el manual de las que solo dan un resumen.
- **Código fuente**: 20 herramientas que no vienen instaladas ahí, como bloodyAD o Rubeus, las funciones de PowerView y Powermad, y lo que NetExec e Impacket
  han añadido desde entonces. Una opción solo es un error si no está en ninguna de las dos versiones.
- **Windows PowerShell 5.1**: los parámetros de sus propios comandos.

Una orden de Linux solo se incluye si todos los ejemplos que tiene en tldr-pages pasan sin ningún aviso. Las demás se cuentan aparte como «no se
comprueba». Todo está en [plugin/scripts/misfirelib/data](../../plugin/scripts/misfirelib/data), con versiones y fechas.

### Nombres que parecen palabras normales

Buscar los nombres del laboratorio con patrones no basta, porque un recurso llamado `HarvestPlans` se parece a cualquier palabra. Misfire funciona
como un corrector ortográfico: enseña una vez cada palabra que no conoce y alguien decide si es normal o del laboratorio. Desde entonces
busca las del laboratorio por todas partes.

## Qué respalda cada comando

| Marca en el informe | Significa |
|---|---|
| Ejecutado | Tu writeup lo muestra con su salida real |
| Ayuda | Sus opciones coinciden con la ayuda de la herramienta |
| Documentación | Alguien lo contrastó con una página oficial, y la página queda apuntada |
| Sin verificar | Nada de lo anterior, y los apuntes lo dicen |
| Nada | Nada de lo anterior, y los apuntes no lo dicen. Hay que resolverlo antes de cerrar |

## Cerrar un módulo

`close` pasa por ocho puertas: formato, placeholders, nombres del laboratorio, comandos, respaldo, cobertura, revisión y que ningún otro módulo cerrado
haya cambiado. Si una falla, el módulo sigue abierto y dice cuál es.

![Tabla del informe: una fila por módulo y una columna por puerta](../img/gates-es.png)

Al cerrarlo, el programa guarda una huella del texto. Desde entonces se ejecuta un hook antes de cada edición de Claude, que detiene las que
cambiarían un módulo cerrado. Para reabrirlo hace falta tu permiso, y queda registrado con el motivo. Lo que edites tú en otro programa
no se detiene, pero la siguiente comprobación lo detecta.

## Qué hay en `.misfire/`

```text
.misfire/
├── .gitignore               nada de esta carpeta va a git
└── curso/
    ├── config.json          rutas, idioma, formato y herramientas preferidas
    ├── words.json           palabras normales y nombres del laboratorio
    ├── coverage/01.csv      dónde ha acabado cada parte del material
    ├── review/01.json       qué dijo el revisor y qué se hizo con ello
    ├── evidence.json        comandos contrastados con documentación
    ├── accepted.json        avisos aceptados a propósito, con su motivo
    ├── state.json           módulos cerrados, con sus huellas y su historial
    ├── backups/
    └── report.html
```

Obsidian ignora las carpetas que empiezan por un punto, así que nada de esto sale en tus búsquedas ni en el grafo.

### Ajustes que conviene conocer

| En `config.json` | Para qué |
|---|---|
| `source.module` | Cómo se llama la carpeta de un módulo, por ejemplo `"Semana {n:02d}*"` |
| `source.writeup` | Cómo empiezan tus writeups, si no los detecta |
| `prefer` | La herramienta principal y las que sustituye, que solo pueden aparecer en un anexo |
| `format.one_line_commands` | Escribir cada comando en una sola línea |
| `annex` | Palabras que marcan un título como anexo |
