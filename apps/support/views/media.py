import os
from django.conf import settings
from django.http import FileResponse, Http404


EXTENSION_CONTENT_TYPES = {
    ".ogg": "audio/ogg",
    ".oga": "audio/ogg",
    ".mp3": "audio/mpeg",
    ".mp4": "video/mp4",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".pdf": "application/pdf",
}


def serve_whatsapp_media(request, filename):
    filepath = os.path.join(settings.MEDIA_ROOT, "whatsapp", filename)

    if not os.path.exists(filepath):
        raise Http404("Fichier introuvable.")

    extension = os.path.splitext(filename)[1].lower()
    content_type = EXTENSION_CONTENT_TYPES.get(
        extension, "application/octet-stream"
    )

    response = FileResponse(open(filepath, "rb"), content_type=content_type)
    response["Access-Control-Allow-Origin"] = "*"
    response["Accept-Ranges"] = "bytes"
    return response