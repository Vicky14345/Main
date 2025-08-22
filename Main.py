from Frontend.GUI import(
    GraphicalUserInterface,
    SetAssistantStatus,
    ShowTextToScreen,
    TempDirectoryPath,
    SetMicrophoneStatus,
    AnswerModifier,
    QueryModifier,
    GetMicrophoneStatus,
    GetAssistantStatus )
from Backend.Model import FirstLayerDMM
from Backend.RealtimeSearchEngine import RealtimeSearchEngine
from Backend.Automation import Automation
from Backend.SpeechToText import SpeechRecognition
from Backend.Chatbot import ChatBot
from Backend.TextToSpeach import TextToSpeech
from dotenv import dotenv_values
from asyncio import run
from time import sleep
import subprocess
import threading
import json
import os
import requests
from io import BytesIO
from bs4 import BeautifulSoup
from bs4.element import Tag
from googletrans import Translator
from Backend.Automation import OpenApp, closeApp 



env_vars = dotenv_values(".env")
Username = env_vars.get("Username")
Assistantname = env_vars.get("Assistantname")
DefaultMessage = f'''{Username} : Hello {Assistantname}, How are you?
{Assistantname} : Welcome {Username}. I am doing well. How may i help you?'''
subprocesses = []
Functions = ["open", "close", "play", "system", "content", "google search", "youtube search"]

def ShowDefaultChatIfNoChats():
    File = open(r'Data\ChatLog.json',"r", encoding='utf-8')
    if len(File.read())<5:
        with open(TempDirectoryPath('Database.data'), 'w', encoding = 'utf-8') as file:
            file.write("")

        with open(TempDirectoryPath('Responses.data'),'w', encoding = 'utf-8') as file:
            file.write(DefaultMessage)

def ReadChatLogJson():
    with open(r'Data\ChatLog.json', 'r', encoding = 'utf-8') as file:
        chatlog_data = json.load(file)
    return chatlog_data

def ChatLogIntegration():
    json_data = ReadChatLogJson()
    MAX_MESSAGES = 10
    if len(json_data) > MAX_MESSAGES:
        json_data = json_data[-MAX_MESSAGES:]
    formatted_chatlog = ""
    for entry in json_data:
        if entry["role"] == "user":
            formatted_chatlog += f"User: {entry['content']}\n"
        elif entry["role"] == "assistant":
            formatted_chatlog += f"Assistant: {entry['content']}\n"
    formatted_chatlog = formatted_chatlog.replace("User", Username + " ") # type: ignore
    formatted_chatlog = formatted_chatlog.replace("Assistant", Assistantname + " ") # type: ignore

    try:
        with open(TempDirectoryPath('Database.data'), 'w', encoding= 'utf-8') as file:
            file.write(AnswerModifier(formatted_chatlog))
    except Exception as e:
        print(f"Error writing to Database.data: {e}")


def ShowChatsOnGUI():
    try:
        with open(TempDirectoryPath('Database.data'), 'r', encoding = 'utf-8') as File:
            Data = File.read()
        if len(str(Data))>0:
            lines = Data.split('\n')
            result = '\n'.join(lines)
            with open(TempDirectoryPath('Responses.data'), 'w', encoding = 'utf-8') as File2:
                File2.write(result)
    except Exception as e:
        print(f"Error in ShowChatsOnGUI: {e}")

def InitialExecution():
    SetMicrophoneStatus("False")
    ShowTextToScreen("")
    ShowDefaultChatIfNoChats()
    ChatLogIntegration()
    ShowChatsOnGUI()

InitialExecution()

speech_stop_flag = threading.Event()

def TextToSpeechWithStop(text):
    from Backend.TextToSpeach import TextToSpeech
    speech_stop_flag.clear()
    TextToSpeech(text, stop_event=speech_stop_flag)

def MainExecution():
    TaskExecution = False
    ImageExecution = False
    ImageGenerationQuery = ""
    SetAssistantStatus("Listening...")
    Query = SpeechRecognition() # type: ignore
    ShowTextToScreen(f"{Username} : {Query}")
    SetAssistantStatus("Thinking...")
    if Query.strip().lower().startswith("important") or Query.strip().lower().startswith("make a note"):
        note_content = Query[7:].strip()
        if note_content:
            with open(TempDirectoryPath('Important.data'), 'a', encoding='utf-8') as note_file:
                note_file.write(note_content + '\n')
            ShowTextToScreen(f"{Assistantname} : Noted: {note_content}")
            SetAssistantStatus("Noted.")
            TextToSpeechWithStop(f"Noted: {note_content}")
        else:
            ShowTextToScreen(f"{Assistantname} : Please provide something to note.")
            SetAssistantStatus("Waiting for note content.")
        return True
    if Query.strip().lower() in ["stop it", "stop"]:
        speech_stop_flag.set()
        ShowTextToScreen(f"{Assistantname} : Speech stopped. Ready for your next query.")
        SetAssistantStatus("Stopped. Awaiting next query...")
        return False
    from Backend.RealtimeSearchEngine import open_social_website
    social_sites = [
        "facebook", "instagram", "twitter", "youtube", "linkedin", "whatsapp",
        "snapchat", "pinterest", "reddit", "tiktok", "telegram", "threads", "discord"
    ]
    opened_any = False
    for site in social_sites:
        if site in Query.lower():
            opened = open_social_website(site)
            if opened:
                ShowTextToScreen(f"{Assistantname} : Opening {site.title()} in your browser.")
                SetAssistantStatus("Answering...")
                TextToSpeechWithStop(f"Opening {site.title()} in your browser.")
                opened_any = True
    if opened_any:
        return True
    try:
        Decision = FirstLayerDMM(Query)
    except Exception as e:
        ShowTextToScreen(f"{Assistantname} : Sorry, I couldn't process your request due to a network or API error.\nError: {e}")
        SetAssistantStatus("Error...")
        print(f"Error in FirstLayerDMM: {e}")
        return
    print("")
    print(f"Decision : {Decision}")
    print("")
    G = any([i for i in Decision if i.startswith("general")])
    R = any([i for i in Decision if i.startswith("realtime")])
    Merged_query = " and ".join(
        [" ".join(i.split()[1:]) for i in Decision if i.startswith("general") or i.startswith("realtime")]
    )
    for decision_item in Decision:
        if not decision_item or not decision_item.strip():
            continue
            
        command_parts = decision_item.lower().split(maxsplit=1)
        
        if len(command_parts) == 0:
            continue

        action = command_parts[0]
        target = command_parts[1] if len(command_parts) > 1 else ""

        if action == "open":
            if target:
                OpenApp(target) 
                TaskExecution = True
                break

        elif action == "close":
            if target:
                closeApp(target)
                TaskExecution = True
                break

    if not TaskExecution:
        for queries in Decision:
            if any(queries.startswith(func) for func in Functions if func not in ["open", "close"]):
                print(f"DEBUG: Decision from FirstLayerDMM: {Decision}")
                run(Automation(list(Decision)))
                TaskExecution = True
                break


    if not TaskExecution:
        for queries in Decision:
            if any(queries.startswith(func) for func in Functions if func not in ["open", "close"]):
                run(Automation(list(Decision)))
                TaskExecution = True
                break

    if ImageExecution == True:
        with open(r"Frontend\Files\ImageGeneration.data" , "w") as file:
            file.write(f"{ImageGenerationQuery},True")
        try:
            p1 = subprocess.Popen(['python', r'Backend\ImageGeneration.py'], 
                                stdout = subprocess.PIPE, stderr = subprocess.PIPE,
                                stdin = subprocess.PIPE, shell=False)
            subprocesses.append(p1)
        except Exception as e:
            print(f"Error starting ImageGeneration.py:{e}")
    if G and R or R:
        SetAssistantStatus("Searching...")
        Answer = RealtimeSearchEngine(QueryModifier(Merged_query))
        ShowTextToScreen(f"{Assistantname} : {Answer}")
        SetAssistantStatus("Answering...")
        TextToSpeechWithStop(Answer)
        return True
    else:
        for Queries in Decision:
            if "general" in Queries:
                SetAssistantStatus("Thinking...")
                QueryFinal = Queries.replace("general", "")
                Answer = ChatBot(QueryModifier(QueryFinal))
                ShowTextToScreen(f"{Assistantname} : {Answer}")
                SetAssistantStatus("Answering...")
                TextToSpeechWithStop(Answer)
                return True
            elif "realtime" in Queries:
                SetAssistantStatus("Searching...")
                QueryFinal = Queries.replace("realtime","")
                Answer = RealtimeSearchEngine(QueryModifier(QueryFinal))
                ShowTextToScreen(f"{Assistantname} : {Answer}")
                SetAssistantStatus("Answering...")
                TextToSpeechWithStop(Answer)
                return True
            elif "exit" in Queries:
                QueryFinal = "Okay, Bye!"
                Answer = ChatBot(QueryModifier(QueryFinal))
                ShowTextToScreen(f"{Assistantname} : {Answer}")
                SetAssistantStatus("Answering...")
                TextToSpeechWithStop(Answer)
                SetAssistantStatus("Answering...")
                os._exit(1)
def FirstThread():
    while True:
        CurrentStatus = GetMicrophoneStatus()
        if CurrentStatus == "True":
            MainExecution()
        else:
            AIStatus = GetAssistantStatus()
            if "Available..." in AIStatus:
                sleep(0.1)
            else:
                SetAssistantStatus("Available...")
def SecondThread():
    GraphicalUserInterface()
if __name__ == "__main__":
    thread2 = threading.Thread(target=FirstThread, daemon=True)
    thread2.start()
    SecondThread()