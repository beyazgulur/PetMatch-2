// PetMatch - Temel İstemci Betiği

// Mobil Menü Aç/Kapat Butonu
document.addEventListener("DOMContentLoaded", function () {
    var navBtn = document.getElementById("navToggle");
    var menu = document.getElementById("menu");

    if (navBtn && menu) {
        navBtn.addEventListener("click", function () {
            menu.classList.toggle("open");
        });
    }
});