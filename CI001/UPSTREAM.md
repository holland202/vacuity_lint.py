# Two reports, ready to post if Chad wants to

Nothing here has been posted, and nobody has been contacted. Each text was checked against the file at the commit it links to. It should be posted by a
person, from their own account, after reading the lines once more: the file may have changed.

## LangGraph

Where: https://github.com/langchain-ai/langgraph/issues/new

> **CI: "Analysing tests with our lint" passes when `make lint_tests` fails**
>
> In [`_lint.yml`](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/.github/workflows/_lint.yml#L70-L79) the step does:
>
> ```sh
> if make lint_tests > /dev/null 2>&1; then
>   make lint_tests
> else
>   echo "lint_tests command not found, skipping step"
> fi
> ```
>
> I think the `if` is meant to ask whether the target exists. It runs the lint, though, so a lint that *fails* also ends up in `else`: the step prints
> "command not found, skipping step" and passes. Format, import order and type errors in `tests/` can't fail CI this way.
>
> `make -n lint_tests` asks the same question without running anything (0 if the target exists, 2 if it doesn't):
> `if make -n lint_tests > /dev/null 2>&1; then`
>
> I haven't checked whether the lint fails today. I found this with a small scanner I'm building with AI help.

## fsspec

Where: https://github.com/fsspec/filesystem_spec/issues/new

> **CI: failing s3fs/gcsfs tests can't fail the `fsspec_friends` job**
>
> The [Test step](https://github.com/fsspec/filesystem_spec/blob/fb4acc383ea0c3caa96f420ebdce8a9b294bcff3/.github/workflows/main.yaml#L169-L175) uses
> `shell: bash -l {0}` and ends with `cd ..`. GitHub runs a custom shell line exactly as written, so there is no `-e` here, and the step reports how
> `cd ..` went rather than how `pytest` went.
>
> `shell: bash -el {0}` would fix it, or dropping the last `cd ..`. #2061 repaired the test collection in this step in June; the step itself could not
> have shown that it was broken.
>
> I haven't checked whether those tests fail today. I found this with a small scanner I'm building with AI help.
