import { useState } from "react";

const CLAUSE_PATTERN = /\b(LEFT JOIN|RIGHT JOIN|INNER JOIN|GROUP BY|ORDER BY|SELECT|FROM|JOIN|WHERE|LIMIT|OFFSET|HAVING)\b/gi;

function formatSql(sql: string): string {
  return sql.trim().replace(/\s+/g, " ").replace(CLAUSE_PATTERN, "\n$1").trim();
}

export default function SqlView({ sql }: { sql: string }) {
  const [copyMessage, setCopyMessage] = useState("");

  async function copySql() {
    try {
      if (!navigator.clipboard?.writeText) {
        throw new Error("Clipboard access is unavailable in this browser.");
      }
      await navigator.clipboard.writeText(sql);
      setCopyMessage("SQL copied.");
    } catch (error) {
      setCopyMessage(error instanceof Error ? error.message : "Could not copy SQL.");
    }
  }

  return (
    <div className="sql-view">
      <div className="sql-toolbar">
        <div>
          <h3>Generated SQL</h3>
          <p>Read-only query generated for this result.</p>
        </div>
        <button type="button" className="secondary-button" onClick={() => void copySql()}>
          Copy SQL
        </button>
      </div>
      <pre className="sql-code"><code>{formatSql(sql)}</code></pre>
      {copyMessage && <p className="sql-copy-status" role="status">{copyMessage}</p>}
    </div>
  );
}
