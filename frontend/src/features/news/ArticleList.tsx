import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "../../lib/api";
import { FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { ToneBadge, type Tone } from "../ai/Tone";
import { useAuth } from "../auth/AuthContext";

interface Article {
  id: number;
  url: string;
  title: string;
  summary: string | null;
  source: string;
  published_at: string;
  is_visible: boolean;
  symbols: string[];
  tone: Tone | null;
}

export function ArticleList({ symbol, pageSize = 20 }: { symbol?: string; pageSize?: number }) {
  const { can } = useAuth();
  const queryClient = useQueryClient();
  const articles = useInfiniteQuery({
    queryKey: ["news", symbol ?? "", pageSize],
    queryFn: ({ pageParam }) =>
      api<Article[]>(`/news?limit=${pageSize}&offset=${pageParam}${symbol ? `&symbol=${encodeURIComponent(symbol)}` : ""}`),
    initialPageParam: 0,
    getNextPageParam: (last, pages) => (last.length === pageSize ? pages.length * pageSize : undefined),
  });
  const change = useMutation({
    mutationFn: ({ id, is_visible }: Pick<Article, "id" | "is_visible">) =>
      api<undefined>(`/news/${id}`, { method: "PATCH", body: { is_visible } }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["news"] }),
  });

  if (articles.isPending) return <Loading label="Loading news…" />;
  const list = articles.data?.pages.flat() ?? [];
  return (
    <>
      <FormMessage error={articles.error ?? change.error} />
      {articles.data && list.length === 0 && (
        <p>No articles yet. They arrive with the data import, which needs an internet connection.</p>
      )}
      {list.length > 0 && (
        <p className="muted">These articles have their real dates. They may be later than the market date of the replay.</p>
      )}
      <ul className="articles">
        {list.map((article) => (
          <li key={article.id}>
            <a href={article.url} target="_blank" rel="noreferrer">{article.title}</a>
            {article.summary && <p>{article.summary}</p>}
            {article.tone && <p><ToneBadge tone={article.tone} /></p>}
            <p className="muted">
              {article.source}, {new Date(article.published_at).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}
              {article.symbols.map((name) => <Link key={name} to={`/market/${name}`}>{name}</Link>)}
              {can("data.manage") && (
                <button
                  type="button"
                  className="secondary"
                  disabled={change.isPending}
                  onClick={() => change.mutate({ id: article.id, is_visible: !article.is_visible })}
                >
                  {article.is_visible ? "Hide" : "Hidden: show again"}
                </button>
              )}
            </p>
          </li>
        ))}
      </ul>
      {articles.hasNextPage && (
        <button type="button" className="secondary" disabled={articles.isFetching} onClick={() => articles.fetchNextPage()}>
          Load older articles
        </button>
      )}
    </>
  );
}
