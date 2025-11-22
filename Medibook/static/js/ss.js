document.addEventListener('DOMContentLoaded', () => {
  // Tab switching
  const tabButtons = document.querySelectorAll('.tab-btn');
  const tabContents = {
    patients: document.getElementById('patients-tab'),
    doctors: document.getElementById('doctors-tab'),
    admin: document.getElementById('admin-tab')
  };

  tabButtons.forEach(btn => {
    btn.addEventListener('click', () => {
      // Update active button
      tabButtons.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');

      // Show selected tab
      const target = btn.dataset.tab;
      Object.values(tabContents).forEach(el => el.classList.remove('active'));
      if (tabContents[target]) {
        tabContents[target].classList.add('active');
      }
    });
  });
});