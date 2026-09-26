// Atualização e busca da tela (PRD-0001 P12, P15, P16; design D5).
// Sem script embutido na página (política de conteúdo de P26). O fragmento vem pronto dos
// modelos do servidor, com escape; DOMParser não executa script. Texto avulso só como texto.
(function () {
  "use strict";
  var INTERVALO = 10000;
  var busca = document.getElementById("busca");
  var seletor = document.getElementById("seletor-de-namespace");
  var botao = document.getElementById("atualizar-agora");
  var namespace = document.body.dataset.namespace;
  var emAndamento = false;

  function aplicarBusca() {
    var termo = (busca.value || "").toLowerCase();
    document.querySelectorAll("section[data-painel]").forEach(function (secao) {
      var escondidos = 0;
      secao.querySelectorAll("tr[data-nome]").forEach(function (linha) {
        var mostra = !termo || linha.dataset.nome.toLowerCase().indexOf(termo) !== -1;
        linha.hidden = !mostra;
        if (!mostra) { escondidos += 1; }
      });
      var contador = secao.querySelector(".escondidos");
      if (contador) {
        contador.textContent = escondidos ? "(" + escondidos + " escondidos pela busca)" : "";
      }
    });
    var endereco = new URL(window.location.href);
    if (termo) { endereco.searchParams.set("busca", busca.value); }
    else { endereco.searchParams.delete("busca"); }
    window.history.replaceState(null, "", endereco.toString());
  }

  function atualizar(forcar) {
    if ((document.hidden && !forcar) || emAndamento) { return; }
    emAndamento = true;
    var endereco = "painel?ns=" + encodeURIComponent(namespace);
    fetch(endereco, { credentials: "same-origin", cache: "no-store" })
      .then(function (resposta) { return resposta.ok ? resposta.text() : null; })
      .then(function (html) {
        if (html === null) { return; }
        var documento = new DOMParser().parseFromString(html, "text/html");
        var novo = documento.getElementById("painel");
        var atual = document.getElementById("painel");
        if (novo && atual) {
          var rolagem = window.scrollY;
          atual.replaceWith(novo);
          aplicarBusca();
          window.scrollTo(0, rolagem);
        }
      })
      .catch(function () { /* a próxima atualização tenta de novo */ })
      .finally(function () { emAndamento = false; });
  }

  busca.addEventListener("input", aplicarBusca);
  busca.addEventListener("keydown", function (evento) {
    if (evento.key === "Enter") { evento.preventDefault(); }
  });
  if (seletor) {
    seletor.addEventListener("change", function () { seletor.form.submit(); });
  }
  botao.addEventListener("click", function () { atualizar(true); });
  document.addEventListener("visibilitychange", function () {
    if (!document.hidden) { atualizar(false); }
  });
  window.setInterval(function () { atualizar(false); }, INTERVALO);
  aplicarBusca();
})();
