export function appendMessage(container, role, text, citations = []) {
  const article = document.createElement("article");
  article.className = `message message-${role}`;
  const label = document.createElement("strong");
  label.textContent = role === "user" ? "나" : "오피스챗봇";
  const body = document.createElement("p");
  body.textContent = text;
  article.append(label, body);
  for (const ref of citations) {
    const source = document.createElement("details");
    const title = document.createElement("summary");
    title.textContent = "근거 · " + ref.title + " " + ref.clause_id;
    const quote = document.createElement("p");
    quote.textContent = ref.text;
    const meta = document.createElement("small");
    meta.textContent = ref.source_ref + " · " + ref.version;
    source.append(title, quote, meta);
    article.append(source);
  }
  container.append(article);
  article.scrollIntoView({ behavior: "smooth", block: "nearest" });
  return (nextText) => { body.textContent = nextText; };
}
