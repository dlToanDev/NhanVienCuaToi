export async function loadReturns() {
  const response = await fetch('/api/returns');
  if (!response.ok) throw new Error('load returns');
  return response.json();
}
