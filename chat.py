from agent.conversation import Conversation, chat


def main() -> None:
    try:
        conversation = Conversation()
    except ValueError as error:
        raise SystemExit(str(error)) from None

    print("DayAlign — Enter /exit to exit.")
    while True:
        try:
            text = input("YOU>\t").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if text == "/exit":
            return
        if text:
            try:
                print(f"DayAlign>\t{chat(conversation, text)}")
            except Exception as error:
                print(f"The response was sent with an error:\n{type(error).__name__}")


if __name__ == "__main__":
    main()
