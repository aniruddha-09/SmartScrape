const typeColors = {
  PERSON: "bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-300",
  ORGANIZATION: "bg-purple-100 text-purple-800 dark:bg-purple-900/30 dark:text-purple-300",
  LOCATION: "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300",
  MISCELLANEOUS: "bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-300",
};

export default function EntityChips({ entities = [] }) {
  if (!entities.length) return null;

  return (
    <div className="flex flex-wrap gap-2">
      {entities.map((entity, i) => (
        <span
          key={`${entity.text}-${i}`}
          className={`badge ${typeColors[entity.label] || typeColors.MISCELLANEOUS}`}
        >
          <span className="mr-1 opacity-70 text-[10px]">{entity.label}</span>
          {entity.text}
        </span>
      ))}
    </div>
  );
}
