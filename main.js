document.addEventListener('click', async (e) => {
  const btn = e.target.closest('.react-btn');
  if (!btn) return;
  const postId = btn.getAttribute('data-id');
  const rtype = btn.getAttribute('data-type');
  try {
    const res = await fetch(`/react/${postId}/${rtype}`, { method: 'POST' });
    const data = await res.json();
    if (data.ok) {
      const root = btn.closest('.actions');
      root.querySelector('.cnt-like').textContent = data.counts.like;
      root.querySelector('.cnt-dislike').textContent = data.counts.dislike;
      root.querySelector('.cnt-heart').textContent = data.counts.heart;
    }
  } catch (err) {
    console.error(err);
  }
});
