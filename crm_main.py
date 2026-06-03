import uvicorn

if __name__ == "__main__":
    uvicorn.run("crm.app:app", host="0.0.0.0", port=8001, reload=False)
