"""Testes de autenticação e transporte sem chamadas externas."""
import httpx
import pytest
from chatwoot_client import CWClient, ErroAPIChatwoot, MediaMessage, Attachment, MimeType


def cliente(handler):
    cw = CWClient(
        "https://chatwoot.exemplo/prefixo",
        "token",
    )
    cabecalhos = dict(cw._http.headers)
    cw._http.close()
    cw._http = httpx.Client(
        base_url="https://chatwoot.exemplo/",
        headers=cabecalhos,
        transport=httpx.MockTransport(handler),
    )
    return cw


def test_sem_conteudo_204():
    with cliente(lambda req: httpx.Response(204)) as cw:
        assert cw._request("DELETE", "api/v1/accounts/1/teams/2") is None


def test_autenticacao_bearer():
    requests = []
    def handler(req):
        requests.append(req)
        return httpx.Response(200, json={})
    with cliente(handler) as cw:
        cw.profile.get()
    assert requests[0].headers["Authorization"] == "Bearer token"
    assert "api_access_token" not in requests[0].headers


def test_prefixo_reverso_e_multipart():
    requests = []
    def handler(req):
        requests.append(req)
        return httpx.Response(200, json={"id": 99})
    with cliente(handler) as cw:
        resposta = cw.messages.send_media(
            1, 2, MediaMessage(
                attachments=[
                    Attachment(b"primeiro", MimeType.TEXT, "a.txt"),
                    Attachment(b"%PDF", MimeType.PDF, "b.pdf"),
                ],
                caption="Nota", private=True,
            ),
        )
    assert resposta == {"id": 99}
    req = requests[0]
    assert req.url.path == "/prefixo/api/v1/accounts/1/conversations/2/messages"
    assert req.headers["Content-Type"].startswith("multipart/form-data; boundary=")
    assert req.content.count(b'name="attachments[]"') == 2
    assert b"primeiro" in req.content and b"%PDF" in req.content
    assert b'name="private"' in req.content and b"true" in req.content


def test_interface_nao_aceita_modo_legado():
    with pytest.raises(TypeError):
        CWClient("https://chatwoot.exemplo", "token", auth_mode="api_access_token")


def test_timeout_nao_repete_envio():
    chamadas = []
    def handler(req):
        chamadas.append(req)
        raise httpx.ReadTimeout("timeout", request=req)
    with cliente(handler) as cw, pytest.raises(ErroAPIChatwoot):
        cw.messages.send_media(
            1, 2, MediaMessage((Attachment(b"ok", MimeType.TEXT, "a.txt"),))
        )
    assert len(chamadas) == 1
