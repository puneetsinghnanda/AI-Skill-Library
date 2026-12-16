/**
 * Pickers for a client, project or system in the admin forms. Each option reads "Name (CODE)", and
 * its value is the code: the API only takes codes. A project or system made before names existed
 * shows its code alone until an admin names it.
 */
import { nameWithCode, useAllClients, useAllProjects, useAllSystems } from '../../api/admin';
import { SelectField } from './parts';

interface PickerProps {
  id: string;
  label: string;
  value: string;
  onChange: (code: string) => void;
  error?: string;
  hint?: string;
}

function Picker({
  list,
  empty,
  ...p
}: PickerProps & {
  list: { items: { code: string; name: string | null }[]; loading: boolean; failed: boolean };
  empty: string;
}) {
  const options = list.items.map((x) => ({ value: x.code, label: nameWithCode(x.name, x.code) }));
  const hint = list.failed
    ? 'The list could not be loaded. Reload the page to try again.'
    : list.loading
      ? 'Loading…'
      : options.length === 0
        ? empty
        : p.hint;
  return (
    <SelectField
      id={p.id}
      label={p.label}
      value={p.value}
      options={options}
      onChange={p.onChange}
      error={p.error}
      hint={hint}
    />
  );
}

export function ClientPicker(p: PickerProps) {
  return <Picker {...p} list={useAllClients()} empty="No clients yet. Create one first." />;
}

export function ProjectPicker(p: PickerProps) {
  return <Picker {...p} list={useAllProjects()} empty="No projects yet. Create one first." />;
}

export function SystemPicker(p: PickerProps) {
  return <Picker {...p} list={useAllSystems()} empty="No systems yet. Create one first." />;
}
