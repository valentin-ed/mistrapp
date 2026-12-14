import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, redirect } from "@tanstack/react-router";
import { useState } from "react";

import { createTodo, deleteTodo, listTodos, updateTodo } from "../api/generated/sdk.gen";
import { unwrap } from "../api/unwrap";

/** The page's one list, invalidated after every mutation so the server stays the truth. */
const TODOS = ["todos"] as const;

/** The todo app: the landing page, which is the app. */
const TodoApp = () => {
  const queryClient = useQueryClient();
  const [title, setTitle] = useState("");

  const todos = useQuery({
    queryKey: TODOS,
    queryFn: () => unwrap(listTodos({ throwOnError: true })),
    // During server rendering there is no same-origin API to call; the loading state below is
    // what the server renders and the hydrated page first shows, so they match.
    enabled: typeof window !== "undefined",
  });

  // `onSettled`, not `onSuccess`: a refusal (a 404 on a double delete) still refreshes the list,
  // and an unhandled rejection there would break the page for nothing.
  const invalidate = () => queryClient.invalidateQueries({ queryKey: TODOS });

  const add = useMutation({
    mutationFn: (newTitle: string) =>
      unwrap(createTodo({ body: { title: newTitle }, throwOnError: true })),
    onSettled: invalidate,
  });
  const toggle = useMutation({
    mutationFn: ({ id, done }: { id: string; done: boolean }) =>
      unwrap(updateTodo({ body: { done }, path: { todo_id: id }, throwOnError: true })),
    onSettled: invalidate,
  });
  const remove = useMutation({
    mutationFn: (id: string) => unwrap(deleteTodo({ path: { todo_id: id }, throwOnError: true })),
    onSettled: invalidate,
  });

  const list = todos.data ?? [];
  const remaining = list.filter((todo) => !todo.done).length;

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (title.trim() === "") {
      return;
    }
    add.mutate(title.trim());
    setTitle("");
  };

  return (
    <main className="mx-auto flex min-h-full max-w-2xl flex-col gap-6 p-8">
      <h1 className="text-3xl font-semibold">Mes tâches</h1>

      <form className="flex gap-2" onSubmit={submit}>
        <label className="sr-only" htmlFor="new-todo">
          Nouvelle tâche
        </label>
        <input
          id="new-todo"
          className="flex-1 rounded-lg border border-gray-300 px-3 py-2"
          value={title}
          maxLength={200}
          placeholder="Que faut-il faire ?"
          onChange={(event) => setTitle(event.target.value)}
        />
        <button
          type="submit"
          className="rounded-lg bg-blue-600 px-4 py-2 font-medium text-white disabled:opacity-50"
          disabled={title.trim() === "" || add.isPending}
        >
          Ajouter
        </button>
      </form>

      {todos.isPending ? (
        <p className="text-sm text-gray-500">Chargement…</p>
      ) : todos.isError ? (
        <p className="text-sm text-red-600">Impossible de charger les tâches.</p>
      ) : (
        <>
          <ul className="flex flex-col gap-2">
            {list.map((todo) => (
              <li className="flex items-center gap-3 rounded-lg border border-gray-200 px-3 py-2" key={todo.id}>
                <input
                  type="checkbox"
                  checked={todo.done}
                  aria-label={todo.done ? `Marquer à faire : ${todo.title}` : `Terminer : ${todo.title}`}
                  onChange={(event) => toggle.mutate({ id: todo.id, done: event.target.checked })}
                />
                <span className={todo.done ? "flex-1 line-through text-gray-400" : "flex-1"}>
                  {todo.title}
                </span>
                <button
                  type="button"
                  className="text-sm text-red-600 hover:underline"
                  aria-label={`Supprimer « ${todo.title} »`}
                  onClick={() => remove.mutate(todo.id)}
                >
                  Supprimer
                </button>
              </li>
            ))}
          </ul>
          <p className="text-sm text-gray-500">
            {remaining === 1 ? "1 tâche restante" : `${remaining} tâches restantes`}
          </p>
        </>
      )}
    </main>
  );
};

export const Route = createFileRoute("/")({
  beforeLoad: ({ context }) => {
    const to = context.landingPath();

    if (to !== undefined && to !== "" && to !== "/") {
      // oxlint-disable-next-line typescript/only-throw-error -- TanStack Router's redirect is thrown, by design
      throw redirect({ href: to });
    }
  },
  component: TodoApp,
});
