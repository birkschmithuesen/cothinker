
(function () {
  var wurzel = document.documentElement;
  function setze() {
    var h = window.visualViewport ? window.visualViewport.height : window.innerHeight;
    wurzel.style.setProperty('--vh', h + 'px');
  }
  setze();
  if (window.visualViewport) {
    window.visualViewport.addEventListener('resize', setze);
  } else {
    window.addEventListener('resize', setze);
  }
})();
