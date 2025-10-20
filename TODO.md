# TODO: Implement move_item service call for local_todo

## Steps to Complete

- [x] Add `async_move_item_to_another_list` method to `LocalTodoListEntity` class in `homeassistant/components/local_todo/todo.py`
  - Acquire locks for both source and destination calendars
  - Find and remove the item from source calendar
  - Add the item to destination calendar
  - Save both entities
- [ ] Verify the implementation by running the test in `test_move_item.py`
- [ ] Ensure both lists are updated and persisted correctly
