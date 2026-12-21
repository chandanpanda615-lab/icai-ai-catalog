try {
  document.documentElement.dataset.theme = localStorage.getItem('icai-theme') || 'light';
} catch { /* Local storage is optional. */ }
