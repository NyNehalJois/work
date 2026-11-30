const sidebarToggle = document.getElementById("sidebarToggle");
const sidebar = document.getElementById("appSidebar");

if (sidebarToggle && sidebar) {
  sidebarToggle.addEventListener("click", () => {
    sidebar.classList.toggle("show");
  });
}
