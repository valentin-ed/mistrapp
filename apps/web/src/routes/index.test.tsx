import { afterEach, describe, expect, mock, test } from "bun:test";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRouter,
} from "@tanstack/react-router";
import type { RouteComponent } from "@tanstack/react-router";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";

import type { TodoOut } from "../api/generated/types.gen";

/** One todo as the API answers it, with the fields the page shows. */
const todo = (title: string, done = false): TodoOut => ({
  id: crypto.randomUUID(),
  title,
  done,
  created_at: "2026-12-14T12:00:00Z",
  updated_at: "2026-12-14T12:00:00Z",
});

/** The list the mocked `listTodos` answers; each test fills its own. */
const state: { todos: TodoOut[]; calls: number; failDeletes: boolean } = {
  todos: [],
  calls: 0,
  failDeletes: false,
};

/** What a delete may answer when the todo is already gone (the page races itself). */
const notFound = { response: { status: 404 }, error: { detail: "Todo not found" } };

mock.module("../api/generated/sdk.gen", () => ({
  listTodos: async () => {
    state.calls += 1;

    return { data: [...state.todos] };
  },
  createTodo: async ({ body }: { body: { title: string } }) => {
    state.todos.push(todo(body.title));

    return { data: state.todos.at(-1) };
  },
  updateTodo: async ({ body, path }: { body: { done: boolean }; path: { todo_id: string } }) => {
    const found = state.todos.find((item) => item.id === path.todo_id);
    if (found) {
      found.done = body.done;
    }

    return { data: found };
  },
  deleteTodo: async ({ path }: { path: { todo_id: string } }) => {
    if (state.failDeletes) {
      // Already deleted: the server answers 404, which the page must survive.
      throw notFound;
    }

    state.todos = state.todos.filter((item) => item.id !== path.todo_id);

    return { data: undefined, response: { status: 204 } };
  },
}));

const renderPage = async (): Promise<{ calls: () => number }> => {
  // Imported after `mock.module` patched the SDK: a static import would bind the real module.
  const { Route: IndexRoute } = await import("./index");
  const Home = IndexRoute.options.component as RouteComponent;

  if (Home === undefined) {
    throw new Error("The index route has no component.");
  }

  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: 0 } },
  });
  const router = createRouter({
    routeTree: createRootRoute({ component: Home, notFoundComponent: () => null }),
    history: createMemoryHistory(),
  });

  render(<RouterProvider router={router} />, {
    wrapper: ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    ),
  });

  return { calls: () => state.calls };
};

afterEach(() => {
  cleanup();
  state.todos = [];
  state.calls = 0;
  state.failDeletes = false;
});

describe("the todo page", () => {
  test("shows its loading state before the list answers", async () => {
    await renderPage();

    expect(await screen.findByText("Chargement…")).toBeTruthy();
  });

  test("lists the todos and counts what is left to do", async () => {
    state.todos = [todo("Acheter du pain"), todo("Payer le loyer", true)];

    await renderPage();

    await screen.findByText("Acheter du pain");
    expect(screen.getByText("Payer le loyer")).toBeTruthy();
    expect(screen.getByText("1 tâche restante")).toBeTruthy();
  });

  test("an empty field keeps the add button disabled", async () => {
    state.todos = [];
    await renderPage();

    const add = await screen.findByRole("button", { name: "Ajouter" });
    expect(add.hasAttribute("disabled")).toBeTrue();
  });

  test("submitting a title creates the todo and refreshes the list", async () => {
    state.todos = [];
    const page = await renderPage();

    await screen.findByRole("button", { name: "Ajouter" });
    const callsBefore = page.calls();

    fireEvent.change(await screen.findByLabelText("Nouvelle tâche"), {
      target: { value: "Balayer" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ajouter" }));

    await screen.findByText("Balayer");
    expect(state.todos.map((item) => item.title)).toEqual(["Balayer"]);
    await waitFor(() => expect(page.calls()).toBeGreaterThan(callsBefore));
  });

  test("deleting a todo asks the server, and a 404 answer does not break the page", async () => {
    state.todos = [todo("Acheter du pain"), todo("Payer le loyer")];
    state.failDeletes = true;
    const page = await renderPage();

    await screen.findByText("Acheter du pain");
    const callsBefore = page.calls();

    const first = screen.getByText("Acheter du pain");
    fireEvent.click(first.closest("li")!.querySelector("button[aria-label]")!);

    // The server says the todo is gone (404): the page survives, and the list is refreshed
    // anyway, so what the server still has comes back — nothing is lost, nothing crashes.
    await waitFor(() => expect(page.calls()).toBeGreaterThan(callsBefore));
    await screen.findByText("Acheter du pain");
    expect(screen.getByText("Payer le loyer")).toBeTruthy();
  });
});
