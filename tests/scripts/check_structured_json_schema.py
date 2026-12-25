"""Testes de saída estruturada: aceitação, recusa, downgrade e schemas de quantidade exata."""
import json
from types import SimpleNamespace

import generation


class UnsupportedSchemaError(Exception):
    status_code = 400


class FakeCompletions:
    def __init__(self, mode="accept"):
        self.mode = mode
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        kind = kwargs["response_format"]["type"]
        if kind == "json_schema" and self.mode == "reject":
            raise UnsupportedSchemaError("response_format json_schema is not supported")
        if kind == "json_schema" and self.mode == "malformed_once":
            self.mode = "accept"
            content = "resposta truncada"
        else:
            content = json.dumps({"ok": True}, ensure_ascii=False)
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=content, refusal=None),
                    finish_reason="stop",
                )
            ]
        )


class FakeClient:
    def __init__(self, mode="accept"):
        self.chat = SimpleNamespace(completions=FakeCompletions(mode))


schema = generation.outline_chunk_json_schema(4)
slides = schema["properties"]["slides"]
assert slides["minItems"] == slides["maxItems"] == 4
assert slides["items"]["additionalProperties"] is False
assert set(slides["items"]["required"]) == {"title", "section", "focus", "layout"}
assert set(schema["required"]) == {"slides"}
assert {"title", "subtitle", "slides"} == set(schema["properties"])
assert len(slides["items"]["properties"]["layout"]["enum"]) == 7

content_schema = generation.slide_content_json_schema(3)
content_items = content_schema["properties"]["slides"]
assert content_items["minItems"] == content_items["maxItems"] == 1
blocks = content_items["items"]["properties"]["blocks"]
assert blocks["minItems"] == blocks["maxItems"] == 3
assert set(blocks["items"]["required"]) == {"heading", "text"}


# 1. Provedor aceita JSON Schema: somente uma chamada estruturada é feita.
client = FakeClient("accept")
result = generation.request_json_with_schema(client, "fake", [], schema)
assert result == {"ok": True}
assert len(client.chat.completions.calls) == 1
assert client.chat.completions.calls[0]["response_format"]["type"] == "json_schema"
assert client.chat.completions.calls[0]["response_format"]["json_schema"]["schema"] == schema
assert client._slideforge_json_schema_supported is True


# 2. Provedor rejeita JSON Schema: a segunda chamada usa o JSON Object atual.
client = FakeClient("reject")
result = generation.request_json_with_schema(client, "fake", [], schema)
assert result == {"ok": True}
assert [call["response_format"]["type"] for call in client.chat.completions.calls] == [
    "json_schema", "json_object"
]
assert client._slideforge_json_schema_supported is False

# A capacidade negativa fica em cache para não repetir a chamada rejeitada.
generation.request_json_with_schema(client, "fake", [], schema)
assert [call["response_format"]["type"] for call in client.chat.completions.calls][-1] == "json_object"
assert len(client.chat.completions.calls) == 3


# 3. Servidores antigos ou templates de GGUF personalizado podem aceitar o parâmetro,
# mas devolver JSON inválido. O código recua para JSON Object e preserva os validadores.
client = FakeClient("malformed_once")
result = generation.request_json_with_schema(client, "fake", [], schema)
assert result == {"ok": True}
assert [call["response_format"]["type"] for call in client.chat.completions.calls] == [
    "json_schema", "json_object"
]
assert client._slideforge_json_schema_supported is False


# 4. Falha de conexão não é confundida com falta de suporte e não é mascarada.
class OfflineCompletions:
    def __init__(self):
        self.calls = 0

    def create(self, **kwargs):
        self.calls += 1
        raise ConnectionError("servidor indisponível")


client = FakeClient()
client.chat.completions = OfflineCompletions()
try:
    generation.request_json_with_schema(client, "fake", [], schema)
    raise AssertionError("A falha de conexão deveria ser propagada.")
except ConnectionError:
    pass
assert client.chat.completions.calls == 1

print("STRUCTURED_JSON_SCHEMA_OK")
