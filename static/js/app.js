// Máscara simples para campos monetários (formato BR: 1.234,56)
document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('input.money').forEach(function (el) {
    el.addEventListener('input', function () {
      let v = el.value.replace(/\D/g, '');
      if (!v) { el.value = ''; return; }
      v = (parseInt(v, 10) / 100).toFixed(2);
      v = v.replace('.', ',').replace(/\B(?=(\d{3})+(?!\d))/g, '.');
      el.value = v;
    });
  });
});
