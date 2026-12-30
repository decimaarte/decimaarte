/* Topo no celular: o botão de busca abre o campo, o de menu abre o painel. Um fecha o outro. */
(function () {
  var head = document.getElementById('site-head');
  var bBusca = document.getElementById('btn-busca');
  var bMenu = document.getElementById('btn-menu');
  var menu = document.getElementById('menu-cel');
  var campo = document.getElementById('site-search-input');
  if (!head || !bBusca || !bMenu || !menu || !campo) return;

  function busca(abrir) {
    head.classList.toggle('busca-aberta', abrir);
    bBusca.setAttribute('aria-expanded', abrir ? 'true' : 'false');
    if (abrir) campo.focus();
  }
  function abrirMenu(abrir) {
    menu.hidden = !abrir;
    head.classList.toggle('menu-aberto', abrir);
    bMenu.setAttribute('aria-expanded', abrir ? 'true' : 'false');
    bMenu.setAttribute('aria-label', abrir ? 'Fechar o menu' : 'Abrir o menu');
  }
  bBusca.addEventListener('click', function () {
    var abrir = !head.classList.contains('busca-aberta');
    abrirMenu(false);
    busca(abrir);
  });
  bMenu.addEventListener('click', function () {
    var abrir = menu.hidden;
    busca(false);
    abrirMenu(abrir);
  });
  document.addEventListener('click', function (e) {
    if (head.contains(e.target)) return;
    busca(false);
    abrirMenu(false);
  });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    if (!menu.hidden) { abrirMenu(false); bMenu.focus(); }
    else if (head.classList.contains('busca-aberta')) { busca(false); bBusca.focus(); }
  });
})();
