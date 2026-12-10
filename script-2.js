(function () {
  var EMAIL = "desmaelpedro@gmail.com";
  var WHATS = "https://wa.me/258857466140";

  var FAQ = [
    { k: ["contacto","contato","contactar","falar","telefone","email","e-mail","whatsapp","numero"],
      a: "Pode falar connosco por e-mail ou WhatsApp. Respondemos assim que possível.",
      l: [["Enviar e-mail", "mailto:" + EMAIL], ["Falar no WhatsApp", WHATS], ["Página de contacto", "#contacto"]] },
    { k: ["anunciar","anuncio","publicidade","publicitar","parceria","patrocinio","patrocinar"],
      a: "Para anunciar ou propor uma parceria, envie-nos uma mensagem com os detalhes da sua proposta.",
      l: [["Enviar e-mail", "mailto:" + EMAIL + "?subject=Publicidade"], ["WhatsApp", WHATS]] },
    { k: ["enviar noticia","sugerir","sugestao","pauta","denuncia","tenho uma noticia","informacao para publicar"],
      a: "Tem uma notícia ou sugestão? Envie-nos o assunto, os factos e, se tiver, fotos ou links. Analisamos tudo antes de publicar.",
      l: [["Enviar e-mail", "mailto:" + EMAIL + "?subject=Sugestão de notícia"], ["WhatsApp", WHATS]] },
    { k: ["erro","corrigir","correcao","errado","incorreto","desatualizado","retificar"],
      a: "Obrigado por avisar. Diga-nos qual é a notícia e o que está errado, para corrigirmos o mais depressa possível.",
      l: [["Reportar erro", "mailto:" + EMAIL + "?subject=Correção de notícia"]] },
    { k: ["remover","apagar","retirar","eliminar conteudo","direitos de autor","copyright","imagem minha"],
      a: "Se acha que algum conteúdo viola os seus direitos ou deve ser removido, contacte-nos indicando o link da página. Analisamos o pedido.",
      l: [["Enviar pedido", "mailto:" + EMAIL + "?subject=Pedido de remoção"], ["Termos de uso", "#termos"]] },
    { k: ["privacidade","dados","cookies","cookie","rgpd","protecao"],
      a: "Explicamos que dados recolhemos, como usamos cookies e anúncios, e quais são os seus direitos na nossa Política de Privacidade.",
      l: [["Política de Privacidade", "#privacidade"]] },
    { k: ["termos","condicoes","regras","utilizacao","copiar","reproduzir","partilhar conteudo"],
      a: "Os conteúdos do site estão protegidos por direitos de autor. Pode citar trechos curtos com indicação da fonte e link para a notícia original. Os detalhes estão nos Termos de uso.",
      l: [["Termos de uso", "#termos"]] },
    { k: ["sobre","quem somos","quem sao","missao","equipa","site"],
      a: "O Notícias Webne é um portal de notícias que procura informar com clareza e responsabilidade, sem sensacionalismo.",
      l: [["Sobre nós", "#sobre"]] },
    { k: ["categoria","seccao","secao","desporto","portugal","noticias","futebol"],
      a: "Publicamos notícias nas secções Portugal e Desporto. Pode navegar pelo menu no topo da página inicial.",
      l: [["Portugal", "#portugal"], ["Desporto", "#desporto"]] },
    { k: ["ola","oi","bom dia","boa tarde","boa noite","ajuda","ajudar"],
      a: "Olá! Sou o assistente do Notícias Webne. Escolha uma opção abaixo ou escreva a sua pergunta.",
      l: [], w: 0.4 },
    { k: ["obrigado","obrigada","valeu","agradeco"],
      a: "De nada! Se precisar de mais alguma coisa, estou por aqui.",
      l: [], w: 0.4 }
  ];

  var CHIPS = [
    ["Contactar", "contacto"],
    ["Anunciar no site", "anunciar"],
    ["Enviar notícia", "enviar noticia"],
    ["Reportar erro", "erro"],
    ["Privacidade", "privacidade"]
  ];

  function norm(s) {
    return s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9@\.\- ]/g, " ");
  }

  /* Palavras curtas só contam quando aparecem isoladas ("oi" não deve acertar em "noite") */
  function find(q) {
    var n = " " + norm(q) + " ", best = null, score = 0;
    FAQ.forEach(function (item) {
      var s = 0;
      item.k.forEach(function (w) {
        var nw = norm(w);
        var hit = nw.length <= 4 ? n.indexOf(" " + nw + " ") !== -1 : n.indexOf(nw) !== -1;
        if (hit) s += nw.length;
      });
      s = s * (item.w || 1);
      if (s > score) { score = s; best = item; }
    });
    return best;
  }

  var css = "\
#wa-btn{position:fixed;left:16px;bottom:calc(16px + env(safe-area-inset-bottom,0px));z-index:900;width:58px;height:58px;border-radius:50%;border:0;background:#1f4fd8;color:#fff;font-size:26px;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.3)}\
#wa-btn:focus-visible,#wa-send:focus-visible,#wa-in:focus-visible,#wa-x:focus-visible,#wa-chips button:focus-visible{outline:3px solid #f2b705;outline-offset:2px}\
#wa-box{position:fixed;right:12px;left:12px;bottom:calc(84px + env(safe-area-inset-bottom,0px));z-index:900;max-width:380px;margin-right:auto;height:min(520px,70vh);display:none;flex-direction:column;background:#fff;color:#16202e;border-radius:20px;box-shadow:0 8px 30px rgba(0,0,0,.3);overflow:hidden;font:15px/1.45 system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif}\
#wa-box.open{display:flex}\
#wa-head{background:#1f4fd8;color:#fff;padding:14px 16px;display:flex;justify-content:space-between;align-items:center;font-weight:600}\
#wa-x{background:none;border:0;color:#fff;font-size:22px;cursor:pointer}\
#wa-msgs{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:10px;background:#f6f7fb}\
.wa-m{max-width:85%;padding:10px 13px;border-radius:16px;word-wrap:break-word}\
.wa-bot{background:#fff;align-self:flex-start;border:1px solid #e4e8f0}\
.wa-me{background:#1f4fd8;color:#fff;align-self:flex-end}\
.wa-links{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}\
.wa-links a{background:#188040;color:#fff;text-decoration:none;padding:7px 12px;border-radius:999px;font-size:13px;font-weight:600}\
#wa-chips{display:flex;gap:6px;overflow-x:auto;padding:8px 12px;background:#f6f7fb;border-top:1px solid #e4e8f0}\
#wa-chips button{flex:none;border:1px solid #1f4fd8;background:#fff;color:#1f4fd8;border-radius:999px;padding:6px 12px;font-size:13px;cursor:pointer}\
#wa-form{display:flex;gap:8px;padding:10px;border-top:1px solid #e4e8f0;background:#fff}\
#wa-in{flex:1;border:1px solid #cfd6e2;border-radius:999px;padding:10px 14px;font-size:16px;background:#fff;color:#16202e}\
#wa-send{border:0;background:#1f4fd8;color:#fff;border-radius:999px;padding:0 16px;font-weight:600;cursor:pointer}";

  function el(tag, cls, txt) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (txt) e.textContent = txt;
    return e;
  }

  function init() {
    var st = el("style"); st.textContent = css; document.head.appendChild(st);

    var btn = el("button"); btn.id = "wa-btn"; btn.type = "button";
    btn.setAttribute("aria-label", "Abrir assistente"); btn.setAttribute("aria-expanded", "false"); btn.textContent = "💬";

    var box = el("div"); box.id = "wa-box";
    box.setAttribute("role", "dialog"); box.setAttribute("aria-label", "Assistente do Notícias Webne");

    var head = el("div"); head.id = "wa-head";
    head.appendChild(el("span", "", "Assistente Webne"));
    var x = el("button"); x.id = "wa-x"; x.type = "button"; x.setAttribute("aria-label", "Fechar"); x.textContent = "✕";
    head.appendChild(x);

    var msgs = el("div"); msgs.id = "wa-msgs"; msgs.setAttribute("aria-live", "polite");
    var chips = el("div"); chips.id = "wa-chips";

    var form = el("form"); form.id = "wa-form";
    var inp = el("input"); inp.id = "wa-in"; inp.type = "text"; inp.placeholder = "Escreva a sua pergunta…";
    inp.setAttribute("aria-label", "Pergunta"); inp.autocomplete = "off";
    var send = el("button", "", "Enviar"); send.id = "wa-send"; send.type = "submit";
    form.appendChild(inp); form.appendChild(send);

    box.appendChild(head); box.appendChild(msgs); box.appendChild(chips); box.appendChild(form);
    document.body.appendChild(btn); document.body.appendChild(box);

    function add(txt, who, links) {
      var m = el("div", "wa-m " + (who === "me" ? "wa-me" : "wa-bot"));
      m.appendChild(el("div", "", txt));
      if (links && links.length) {
        var w = el("div", "wa-links");
        links.forEach(function (l) {
          var a = el("a", "", l[0]); a.href = l[1];
          if (/^https?:/.test(l[1])) { a.target = "_blank"; a.rel = "noopener"; }
          else if (l[1].charAt(0) === "#") { a.addEventListener("click", function () { toggle(false); }); }
          w.appendChild(a);
        });
        m.appendChild(w);
      }
      msgs.appendChild(m);
      msgs.scrollTop = msgs.scrollHeight;
    }

    function ask(q) {
      q = q.trim(); if (!q) return;
      add(q, "me");
      var r = find(q);
      setTimeout(function () {
        if (r) add(r.a, "bot", r.l);
        else add("Não encontrei uma resposta para isso. Fale diretamente connosco e ajudamos.", "bot",
          [["Enviar e-mail", "mailto:" + EMAIL], ["WhatsApp", WHATS]]);
      }, 250);
    }

    CHIPS.forEach(function (c) {
      var b = el("button", "", c[0]); b.type = "button";
      b.onclick = function () { ask(c[1]); };
      chips.appendChild(b);
    });

    var started = false;
    function toggle(open) {
      box.classList.toggle("open", open);
      btn.style.display = open ? "none" : "block";
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      if (open && !started) {
        started = true;
        add("Olá! 👋 Sou o assistente do Notícias Webne. Como posso ajudar?", "bot");
      }
      if (open) inp.focus(); else btn.focus();
    }
    btn.onclick = function () { toggle(true); };
    x.onclick = function () { toggle(false); };
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && box.classList.contains("open")) toggle(false); });
    form.onsubmit = function (e) { e.preventDefault(); var v = inp.value; inp.value = ""; ask(v); };
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
