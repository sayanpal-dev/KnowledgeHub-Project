import asyncio

from dotenv import load_dotenv

from google.adk.apps import App
from google.adk.runners import InMemoryRunner
from google.genai import types

from knowledgehub.adk.agent import root_agent


APP_NAME = "knowledgehub_adk_demo"
USER_ID = "synthetic_officer_001"


async def main():

    load_dotenv(override=True)

    app = App(
        name=APP_NAME,
        root_agent=root_agent
    )

    runner = InMemoryRunner(app=app)

    session = await runner.session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID
    )

    question = (
        "Review synthetic claim CLM-1004. "
        "Retrieve its claim details and relevant policy "
        "or SOP evidence. Provide a concise preliminary "
        "summary with citations."
    )

    message = types.Content(
        role="user",
        parts=[
            types.Part.from_text(text=question)
        ]
    )

    async for event in runner.run_async(
        user_id=USER_ID,
        session_id=session.id,
        new_message=message
    ):

        if event.content and event.content.parts:

            for part in event.content.parts:

                if part.function_call:
                    print(
                        "TOOL CALL:",
                        part.function_call.name
                    )

                elif part.function_response:
                    print(
                        "TOOL RESULT:",
                        part.function_response.name
                    )

                elif part.text:
                    print("AGENT:", part.text)


if __name__ == "__main__":
    asyncio.run(main())