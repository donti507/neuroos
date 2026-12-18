const menu = document.querySelector('.menu');
menu.addEventListener('click', () => {
  const open = document.querySelector('#primary-nav').classList.toggle('open');
  menu.setAttribute('aria-expanded', open);
});
