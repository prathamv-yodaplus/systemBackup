export const DOC_TYPES = [
  { value: 'passport',              label: 'Passport',                    icon: '🛂' },
  { value: 'driving_licence',       label: 'Driving Licence',             icon: '🪪' },
  { value: 'pan',                   label: 'PAN Card',                    icon: '💳' },
  { value: 'commercial_invoice',    label: 'Commercial Invoice',          icon: '🧾' },
  { value: 'packing_list',          label: 'Packing List',                icon: '📦' },
  { value: 'bill_of_lading',        label: 'Bill of Lading / Airway Bill',icon: '🚢' },
  { value: 'certificate_of_origin', label: 'Certificate of Origin',       icon: '📜' },
  { value: 'bill_of_entry',         label: 'Bill of Entry',               icon: '🏛️' },
  { value: 'other',                 label: 'Other',                       icon: '📄' },
] as const;

export type DocType = (typeof DOC_TYPES)[number]['value'];

export const FIELD_CONFIG: Record<DocType, { key: string; label: string; placeholder: string }[]> = {
  passport: [
    { key: 'name',            label: 'Full Name',       placeholder: 'As it appears on passport' },
    { key: 'passport_number', label: 'Passport Number', placeholder: 'e.g. A1234567' },
    { key: 'date_of_birth',   label: 'Date of Birth',   placeholder: 'DD/MM/YYYY or DD-MM-YYYY' },
  ],
  driving_licence: [
    { key: 'name',          label: 'Full Name',       placeholder: 'As it appears on licence' },
    { key: 'dl_number',     label: 'Licence Number',  placeholder: 'e.g. MH01201100123' },
    { key: 'date_of_birth', label: 'Date of Birth',   placeholder: 'DD/MM/YYYY or DD-MM-YYYY' },
  ],
  pan: [
    { key: 'name',          label: 'Full Name',   placeholder: 'As it appears on PAN card' },
    { key: 'pan_no',        label: 'PAN Number',  placeholder: 'ABCDE1234F format' },
    { key: 'date_of_birth', label: 'Date of Birth', placeholder: 'DD/MM/YYYY or DD-MM-YYYY' },
  ],
  commercial_invoice:    [],
  packing_list:          [],
  bill_of_lading:        [],
  certificate_of_origin: [],
  bill_of_entry:         [],
  other:                 [],
};
