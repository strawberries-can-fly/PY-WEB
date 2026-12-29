from mcp.server.mcpserver.exceptions import ToolError


def enregistrer(serializer, **save_kwargs):
    if not serializer.is_valid():
        details = "; ".join(
            f"{champ} : {' '.join(str(message) for message in messages)}"
            for champ, messages in serializer.errors.items()
        )
        raise ToolError(f"Donnees refusees - {details}")
    serializer.save(**save_kwargs)
    return serializer.data
