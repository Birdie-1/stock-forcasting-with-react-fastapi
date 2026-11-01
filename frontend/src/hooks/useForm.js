import { useState } from 'react';

/**
 * Form state plus `bind(field, parse?)`, which returns the `value` / `onChange`
 * props for one input. `parse` converts the raw string (e.g. parseInt).
 */
export function useForm(initialValues) {
  const [values, setValues] = useState(initialValues);

  const bind = (field, parse = (value) => value) => ({
    value: values[field],
    onChange: (e) => setValues((current) => ({ ...current, [field]: parse(e.target.value) })),
  });

  return { values, bind };
}
