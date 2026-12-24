export function payload(form) {
  return { street: form.street.trim(), phone: form.phone };
}

export function save(send, form) {
  return send('/api/address', { method: 'PUT', body: JSON.stringify(payload(form)) });
}
