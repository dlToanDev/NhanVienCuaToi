export function payload(form) {
  return { name: form.name.trim(), phone: form.phone };
}

export function save(send, form) {
  return send('/api/profile', { method: 'PUT', body: JSON.stringify(payload(form)) });
}
