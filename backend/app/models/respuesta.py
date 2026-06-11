"""Modelo de respuestas de formulario.

Cuando un funcionario completa el formulario asociado a una actividad
(nodo) de una política de negocio, sus datos se persisten como una
"respuesta de formulario". Los archivos adjuntos (imágenes, PDFs, etc.)
se guardan mediante StorageService y aquí solo se conserva su metadata.

Se define como módulo aparte (no toca el módulo documental por trámite)
para no romper nada y porque el contexto aquí es política+nodo, no trámite.
"""

# Nombre de la colección en MongoDB
COLECCION_RESPUESTAS = "respuestas_formulario"
