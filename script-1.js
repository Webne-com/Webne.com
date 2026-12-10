/* Título da página acompanha a secção aberta */
(function () {
  var BASE = "Notícias Webne";
  var T = {
    galiza: "Buscas reforçadas na Galiza por três portugueses desaparecidos | " + BASE,
    liverpool: "Liverpool x FC Porto: Anfield recebe o jogo da Champions League | " + BASE,
    sobre: "Sobre nós | " + BASE,
    contacto: "Contacto | " + BASE,
    privacidade: "Política de Privacidade | " + BASE,
    termos: "Termos de Uso | " + BASE
  };
  var HOME = document.title;
  function upd() { document.title = T[location.hash.slice(1)] || HOME; }
  window.addEventListener("hashchange", upd);
  upd();
})();
