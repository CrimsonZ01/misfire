"""Every message, in English and Spanish. {names in braces} are filled in by each check."""

CHECKS = {
    # code: (group, severity, English, Spanish)
    "bom": ("format", "S3", "The file {is_or_not} with a UTF-8 BOM, and this notebook is set up the other way round.", "El archivo {is_or_not} con BOM UTF-8 y este cuaderno está configurado al revés."),
    "newline": ("format", "S3", "{n} lines do not end like the rest of the file ({want}).", "{n} líneas no terminan como el resto del archivo ({want})."),
    "fence-open": ("format", "S2", "This code block is never closed, so everything below it is shown as code.", "Este bloque de código no se cierra, así que todo lo de debajo se ve como código."),
    "fence-language": ("format", "S3", "Code block without a language.", "Bloque de código sin lenguaje."),
    "table": ("format", "S3", "This row has {got} cells and the header has {want}.", "Esta fila tiene {got} celdas y la cabecera tiene {want}."),
    "heading": ("format", "S3", "Heading jumps from level {before} to level {after}.", "El título salta del nivel {before} al {after}."),
    "spaces": ("format", "S3", "Tab or spaces at the end of the line.", "Tabulador o espacios al final de la línea."),
    "bare": ("format", "S3", "<{name}> outside code: a Markdown page shows nothing there. Put it between backticks.", "<{name}> fuera de código: al ver la página no aparece nada. Ponlo entre comillas invertidas."),
    "empty-link": ("format", "S3", "Link with no address or no text.", "Enlace sin dirección o sin texto."),
    "bad-character": ("format", "S3", "Damaged or invisible character: {what}.", "Carácter dañado o invisible: {what}."),
    "code-character": ("format", "S2", "{what} inside a command: it will not work when pasted.", "{what} dentro de un comando: no funcionará al pegarlo."),
    "numbering": ("format", "S3", "Module numbering: {what}.", "Numeración de módulos: {what}."),
    "long-line": ("format", "S4", "{n} lines of prose have more than {limit} characters.", "{n} líneas de texto tienen más de {limit} caracteres."),
    "split-command": ("format", "S3", "Command split over several lines. This notebook keeps each command on one line.", "Comando partido en varias líneas. Este cuaderno escribe cada comando en una sola."),
    "undefined": ("placeholders", "S2", "<{name}> is used but no legend defines it, so nobody knows what to write there.", "<{name}> se usa pero ninguna leyenda lo define, así que no se sabe qué poner."),
    "defined-twice": ("placeholders", "S3", "<{name}> is defined twice (also on line {other}).", "<{name}> está definido dos veces (también en la línea {other})."),
    "unused": ("placeholders", "S4", "{n} placeholders are defined and never used: {names}.", "{n} placeholders están definidos y no se usan: {names}."),
    "name-style": ("placeholders", "S3", "<{name}> breaks the naming rule: capitals, digits and underscores.", "<{name}> no sigue la norma de nombres: mayúsculas, cifras y guion bajo."),
    "no-example": ("placeholders", "S3", "<{name}> has no example in the legend.", "<{name}> no tiene ejemplo en la leyenda."),
    "badly-filled": ("placeholders", "S2", "Filled in with the examples of the legend it becomes `{result}`: {why}.", "Al rellenarlo con los ejemplos de la leyenda queda `{result}`: {why}."),
    "lab-address": ("names", "S3", "Literal {what} from a lab.", "{what} literal de un laboratorio."),
    "lab-name": ("names", "S3", "`{name}` is a name from the lab. Use a placeholder.", "`{name}` es un nombre del laboratorio. Usa un placeholder."),
    "lab-exercise": ("names", "S3", "Leftover of the exercise: question, hint, flag or answer.", "Resto del ejercicio: pregunta, pista, flag o respuesta."),
    "new-words": ("names", "S4", "{n} words nobody has sorted yet: they could be names from the lab.", "{n} palabras sin clasificar: podrían ser nombres del laboratorio."),
    "option": ("commands", "S2", "`{tool}` has no option `{what}`.", "`{tool}` no tiene la opción `{what}`."),
    "retired": ("commands", "S2", "`{tool}` still accepts `{what}`, but it no longer does anything.", "`{tool}` todavía acepta `{what}`, pero ya no hace nada."),
    "subcommand": ("commands", "S2", "`{what}` does not exist.", "`{what}` no existe."),
    "module": ("commands", "S2", "`{tool}` has no module `{what}`.", "`{tool}` no tiene el módulo `{what}`."),
    "module-removed": ("commands", "S2", "The module `{what}` of `{tool}` was removed: it only prints a notice.", "El módulo `{what}` de `{tool}` se retiró: solo muestra un aviso."),
    "module-option": ("commands", "S2", "Unknown module option, `{what}`: the tool ignores it without a word.", "Opción de módulo desconocida, `{what}`: la herramienta la ignora sin avisar."),
    "arguments": ("commands", "S2", "`{tool}` takes {want} here, and this has {got}.", "`{tool}` lleva {want} aquí, y este tiene {got}."),
    "unquoted": ("commands", "S3", "`{what}` without quotes: a password with a space or a `*` breaks the command.", "`{what}` sin comillas: una contraseña con un espacio o un `*` rompe el comando."),
    "name": ("commands", "S2", "There is no tool called `{what}`.", "No hay ninguna herramienta que se llame `{what}`."),
    "risky": ("commands", "S1", "{why}", "{why}"),
    "alternative": ("commands", "S3", "`{tool}` belongs in an annex. The main tool here is `{use}`.", "`{tool}` va en un anexo. La herramienta principal aquí es `{use}`."),
    "unverified": ("evidence", "S3", "Nothing backs this command and the notes do not say so.", "Nada respalda este comando y los apuntes no lo dicen."),
    "not-covered": ("coverage", "S2", "{file} does not appear in the coverage table.", "{file} no aparece en la tabla de cobertura."),
    "gap": ("coverage", "S2", "Missing from the notes: {what}.", "Falta en los apuntes: {what}."),
    "bad-row": ("coverage", "S3", "Coverage table, row {row}: {what}.", "Tabla de cobertura, fila {row}: {what}."),
    "no-coverage": ("coverage", "S2", "Module {n} has no coverage table.", "El módulo {n} no tiene tabla de cobertura."),
    "closed-changed": ("closed", "S1", "Module {n} was closed on {at} and its text has changed since.", "El módulo {n} se cerró el {at} y su texto ha cambiado."),
}

GROUPS = {
    "format": ("Format and encoding", "Formato y codificación"),
    "placeholders": ("Placeholders", "Placeholders"),
    "names": ("Names from the lab", "Nombres del laboratorio"),
    "commands": ("Commands", "Comandos"),
    "evidence": ("Evidence", "Respaldo"),
    "coverage": ("Coverage of the material", "Cobertura del material"),
    "review": ("Review by the read-only agent", "Revisión del agente de solo lectura"),
    "closed": ("Closed modules", "Módulos cerrados"),
}

WORDS = {
    "pending": ("pending", "pendiente"), "written": ("written", "redactado"), "audited": ("audited", "auditado"),
    "closed": ("closed", "cerrado"), "changed": ("changed after closing", "cambiado tras cerrarlo"),
    "address": ("IP address", "Dirección IP"), "sid": ("SID", "SID"), "hash": ("hash", "Hash"), "domain": ("domain", "Dominio"), "mail": ("e-mail address", "Correo"),
    "machine": ("machine name", "Nombre de equipo"), "secret": ("password", "Contraseña"),
    "saved": ("is saved", "está guardado"), "not saved": ("is not saved", "no está guardado"),
    "nbsp": ("non-breaking space", "espacio duro"), "zero-width": ("zero-width character", "carácter de ancho cero"), "quotes": ("curly quote", "comilla tipográfica"),
    "dash": ("long dash instead of a hyphen", "guion largo en lugar de guion"), "replacement": ("replacement character U+FFFD", "carácter de sustitución U+FFFD"),
    "mojibake": ("text decoded with the wrong encoding", "texto leído con otra codificación"), "cjk": ("Chinese, Japanese or Korean character", "carácter chino, japonés o coreano"),
    "control": ("control character", "carácter de control"), "bom-inside": ("BOM in the middle of the file", "BOM en mitad del archivo"),
    "repeated-dc": ("DC= twice", "DC= repetido"), "repeated-domain": ("the domain appears twice", "el dominio aparece dos veces"), "double-dot": ("two dots or two @ in a row", "dos puntos o dos arrobas seguidos"),
    "still-empty": ("a placeholder has no example", "un placeholder no tiene ejemplo"),
    "missing number": ("module {n} is not written yet, and a later one is", "el módulo {n} todavía no está, y uno posterior sí"), "repeated number": ("module {n} appears twice", "el módulo {n} aparece dos veces"),
    "wrong total": ("module {n} says there are {got} modules and the course has {want}", "el módulo {n} dice que hay {got} módulos y el curso tiene {want}"),
    "unknown status": ("unknown status `{v}`", "estado desconocido `{v}`"), "unknown role": ("unknown role `{v}`", "papel desconocido `{v}`"),
    "still pending": ("still pending", "sigue pendiente"), "no such heading": ("the notes have no heading `{v}`", "los apuntes no tienen el título `{v}`"),
    "did you mean": ("Similar", "Parecidas"), "use instead": ("Use", "Usa"), "passed": ("passed", "bien"), "failed": ("failed", "falla"), "waiting": ("not done", "sin hacer"), "accepted": ("accepted", "aceptadas"),
    "help": ("matches the tool's own help", "coincide con la ayuda de la herramienta"), "ran": ("run in your writeup, with output", "ejecutado en tu writeup, con salida"),
    "docs": ("checked against documentation", "contrastado con documentación"), "shown": ("shown in the course material", "aparece en el material del curso"),
    "labelled": ("labelled as unverified in the notes", "marcado como sin verificar en los apuntes"), "none": ("nothing backs it", "nada lo respalda"),
    "system": ("system commands, not checked", "órdenes del sistema, no se comprueban"),
}


def pick(pair, lang):
    return pair[1 if lang == "es" else 0]


def word(key, lang, **values):
    return pick(WORDS[key], lang).format(**values)


def message(code, lang, values):
    return pick(CHECKS[code][2:], lang).format(**values)
