-- The local draft receipt contains no recipient name or chat text.
local _, TF = ...
local current, lastKind, lastTarget, lastText, prepared, preparedText
local uninterrupted = false
local reset, openedRoute
local observed = setmetatable({}, {__mode="k"})
local function interrupt(box)
    if current == box then
        uninterrupted, prepared, preparedText = false,nil,nil
    end
end
local function observe(box, wim)
    if observed[box] then return end
    observed[box] = true
    local function closed(self)
        if current == self then reset() end
    end
    box:HookScript("OnHide", closed)
    if wim then
        box:HookScript("OnEnterPressed",function(self)
            if current==self and lastText and lastText~="" and self:GetText()=="" then TF.remember(self) end
        end)
    end
    if hooksecurefunc and box.ClearChat then hooksecurefunc(box,"ClearChat",closed) end
    box:HookScript("OnMouseDown", interrupt)
    box:HookScript("OnKeyUp",function(self,key)
        if key=="END" and current==self and self:HasFocus() and not InCombatLockdown()
            and not IsShiftKeyDown() and not IsControlKeyDown() and not IsAltKeyDown() then
            local text=self:GetText()
            if (not issecretvalue or not issecretvalue(text)) and self:GetCursorPosition()==#text then
                self:HighlightText(0,0)
                TF.prepareAppend(self)
            end
        end
    end)
    box:HookScript("OnKeyDown",function(self,key)
        if (IsControlKeyDown() and key=="A") or key=="LEFT" or key=="RIGHT" or
           key=="HOME" or key=="END" or key=="UP" or key=="DOWN" then interrupt(self) end
    end)
end
local serial = math.random(1, 16777214)
local destinations, nextDestination = {}, math.random(1, 16777214)
local destination, fingerprint
local revision = 0
reset = function()
    openedRoute=nil
    uninterrupted = false
    current, lastKind, lastTarget, lastText, prepared, preparedText = nil,nil,nil,nil,nil,nil
end
function TF.prepareAppend(box)
    prepared, preparedText = box, box:GetText()
end

function TF.draftStatus()
    local box = TF.activeChatBox() or current
    if not TF.db or not TF.db.enabled or not box or not box:IsVisible()
       or InCombatLockdown() then
        reset()
        return
    end
    local password,secure,ime=box:IsPassword(),box:IsSecureText(),box:IsInIMECompositionMode()
    if (issecretvalue and (issecretvalue(password) or issecretvalue(secure) or issecretvalue(ime))) or
       password or secure or ime then
        reset()
        return
    end
    local route = TF.context(box)
    if not route or not TF.available(route) then reset(); return end
    local text = box:GetText()
    if (issecretvalue and issecretvalue(text)) or text:match("^%s*/") then reset(); return end
    if current ~= box or lastKind ~= route.kind or lastTarget ~= route.target then
        if not box:HasFocus() then reset(); return end
        if current then prepared,preparedText=nil,nil end
        serial = serial % 16777215 + 1
        revision = 0
        current, lastKind, lastTarget = box, route.kind, route.target
        local key = route.kind .. ":" .. tostring(route.target or "")
        if not destinations[key] then
            nextDestination = nextDestination % 16777215 + 1
            destinations[key] = nextDestination
        end
        destination = destinations[key]
        uninterrupted = false
        observe(box,route.wim)
    end
    if text ~= lastText then
        revision = (revision + 1) % 256
        lastText = text
        fingerprint = 0
        for i=1,#text do fingerprint = (fingerprint*31 + text:byte(i)) % 65521 end
    end
    if preparedText ~= text then prepared, preparedText = nil,nil end
    if #text>255 then reset(); return end
    if not box:HasFocus() then
        return serial,revision,#text,0,8,destination,fingerprint,route
    end
    -- Ctrl+Space can leave a space in the focused chat. Its bytes still count
    -- toward the native limit and the companion's insertion confirmation.
    local blank = not text:find("%S")
    local atEnd = box:GetCursorPosition() == #text
    if blank or prepared == box then uninterrupted = true end
    if not atEnd then
        interrupt(box)
    end
    local bytes = #text
    local maxBytes, maxLetters = box:GetMaxBytes(), box:GetMaxLetters()
    local room = 255 - bytes
    if maxBytes > 0 then room = math.min(room, maxBytes-bytes) end
    if maxLetters > 0 then room = math.min(room, maxLetters-box:GetNumLetters()) end
    local flags = (blank or prepared == box) and 1 or 0
    if not blank and uninterrupted then flags = flags + 4 end
    if text ~= "" and not text:match("%s$") then flags = flags + 2 end
    if serial==openedRoute then flags=flags+16 end
    return serial,revision,bytes,math.max(0,room),flags,destination,fingerprint,route
end

function TF.markOpened()
    openedRoute=TF.draftStatus()
end

function TF.focusPausedDraft()
    if not current or not GetCurrentKeyBoardFocus or GetCurrentKeyBoardFocus() then return end
    local _,_,_,_,flags,_,_,route=TF.draftStatus()
    if flags==8 then
        if route.wim then current:SetFocus() else ChatFrameUtil.ActivateChat(current) end
    end
end

function TF.initVoiceDraft(mic, showDestination, onCompanionReady)
    local badge=CreateFrame("Frame",nil,UIParent)
    badge:SetFrameStrata("TOOLTIP")
    badge:Hide()
    local tiles={}
    for i=1,68 do tiles[i]=badge:CreateTexture(nil,"OVERLAY"); tiles[i]:Hide() end
    local bindingOwner=CreateFrame("Frame",nil,UIParent)
    local bridgeKey, bridgeAction, repeatKey
    local function bindingValid(key,action)
        if not key then return false end
        local chord="CTRL-SHIFT-F"..key
        return GetBindingAction(chord,true)==action and GetBindingAction(chord,false)==""
    end
    local function reserve(action,highest)
        for n=highest,highest-5,-1 do
            local chord="CTRL-SHIFT-F"..n
            if GetBindingAction(chord,true)=="" then
                SetOverrideBinding(bindingOwner,false,chord,action)
                if bindingValid(n,action) then return n end
            end
        end
    end
    local function checkBindings()
        if InCombatLockdown() or not SetOverrideBinding then return end
        local action=TF.companionReady and "TALKINGFOREVER_DRAFT" or "TALKINGFOREVER_COMPANION"
        if bridgeAction==action and bindingValid(bridgeKey,action) then
            if not TF.companionReady or bindingValid(repeatKey,"TALKINGFOREVER_REPEAT") then return end
        end
        ClearOverrideBindings(bindingOwner)
        bridgeAction=action
        -- A delayed confirmation keystroke must never open chat after setup.
        bridgeKey=reserve(action,TF.companionReady and 12 or 6)
        repeatKey=TF.companionReady and bridgeKey and reserve("TALKINGFOREVER_REPEAT",12)
    end
    local function canUseBinding(activeChat)
        return not InCombatLockdown() and not activeChat and GetCurrentKeyBoardFocus
            and not GetCurrentKeyBoardFocus() and bindingValid(bridgeKey,bridgeAction)
    end
    function TalkingForever_ConfirmCompanion()
        if TF.companionReady or not canUseBinding(TF.activeChatBox()) then return end
        TF.companionReady=true
        C_Timer.After(0,checkBindings)
        onCompanionReady()
    end
    bindingOwner:RegisterEvent("PLAYER_ENTERING_WORLD")
    bindingOwner:RegisterEvent("PLAYER_REGEN_ENABLED")
    bindingOwner:RegisterEvent("UPDATE_BINDINGS")
    bindingOwner:SetScript("OnEvent",function() C_Timer.After(0,checkBindings) end)
    local previous, scale, lastRows, micVisible, micBounds
    local epoch=math.random(1,16777215)
    local commands={204,91,math.floor(epoch/65536),math.floor(epoch/256)%256,epoch%256,0,0,0,0}
    local function drawRows(values,offset)
        for row,v in ipairs(values) do
            for half=0,1 do
                local nibble=half==0 and math.floor(v/16) or v%16
                local r=(1+math.floor(nibble/4))*16/255
                local g=(1+nibble%4)*16/255
                tiles[(offset+row-1)*2+half+1]:SetColorTexture(r,g,24/255,1)
            end
        end
    end
    local function drawCommands()
        local checksum=0
        for i=1,8 do checksum=(checksum+i*commands[i])%251 end
        commands[9]=checksum
        drawRows(commands,18)
    end
    drawCommands()
    function TF.micAction(action)
        -- Keep the last four clicks in order across frames skipped by the companion.
        commands[6]=(commands[6]+1)%256
        commands[7]=(commands[7]*4+action)%256
        drawCommands()
    end
    local function update()
        local id,rev,used,room,flags,dest,signature,route
        if TF.companionReady then id,rev,used,room,flags,dest,signature,route=TF.draftStatus() end
        local activeChat=TF.activeChatBox()
        local idleBinding=not id and canUseBinding(activeChat)
        local canConfirm=not TF.companionReady and idleBinding
        local canOpen=TF.companionReady and bridgeAction=="TALKINGFOREVER_DRAFT" and TF.db.enabled and idleBinding
        local showMic=TF.companionReady and mic and mic:IsVisible()
        if showMic and showDestination then showDestination(route, activeChat, flags==8) end
        if not id and not canOpen and not canConfirm and not showMic then badge:Hide(); return end
        local width=GetPhysicalScreenSize()
        if not width or width <= 0 then badge:Hide(); return end
        local px=UIParent:GetWidth()/width
        if px ~= scale then
            scale=px
            badge:ClearAllPoints()
            badge:SetPoint("BOTTOMLEFT",UIParent,"BOTTOMLEFT",4*px,px)
            badge:SetSize(102*px,6*px)
            for i,tile in ipairs(tiles) do
                tile:ClearAllPoints()
                tile:SetPoint("TOPLEFT",badge,"TOPLEFT",math.floor((i-1)/2)*3*px,-((i-1)%2)*3*px)
                tile:SetSize(3*px,3*px)
            end
        end
        if showMic~=micVisible then
            for i=37,54 do tiles[i]:SetShown(showMic and true or false) end
            micVisible=showMic
        end
        local bounds={0,0,0,0,0,0,0}
        if showMic then
            local left,top=mic:GetLeft(),mic:GetTop()
            local parentLeft,parentTop=UIParent:GetLeft(),UIParent:GetTop()
            if left and top and parentLeft and parentTop and px>0 then
                local x=math.floor((left-parentLeft)/px+.5)
                local y=math.floor((parentTop-top)/px+.5)
                local size=math.floor(mic:GetWidth()/px+.5)
                if x>=0 and x<65536 and y>=0 and y<65536 and size>0 and size<256 then
                    bounds={215,math.floor(x/256),x%256,math.floor(y/256),y%256,size,0}
                    for i=1,6 do bounds[7]=(bounds[7]+i*bounds[i])%251 end
                end
            end
        end
        local geometry=string.char(unpack(bounds))
        if geometry~=micBounds then
            micBounds=geometry
            for i=55,68 do tiles[i]:SetShown(bounds[1]~=0) end
            drawRows(bounds,27)
        end
        local choosing=TF.choosingDestination and TF.choosingDestination() and 1 or 0
        if commands[8]~=choosing then
            commands[8]=choosing
            drawCommands()
        end
        local values={}
        if canConfirm then
            values={214,59,bridgeKey,255-bridgeKey,148}
        elseif canOpen then
            values={213,58,bridgeKey,255-bridgeKey,147}
            if bindingValid(repeatKey,"TALKINGFOREVER_REPEAT") then
                values[6],values[7]=repeatKey,255-repeatKey
            end
        elseif id then
            values={165,math.floor(id/65536),math.floor(id/256)%256,id%256,rev,used,room,flags,0,90}
            for i=1,8 do values[9]=(values[9]+i*values[i])%251 end
            values[11],values[12],values[13]=math.floor(dest/65536),math.floor(dest/256)%256,dest%256
            values[14],values[15],values[16]=math.floor(signature/256),signature%256,0
            for i=1,15 do values[16]=(values[16]+i*values[i])%251 end
            values[17]=math.floor(GetTime()*4)%256
            values[18]=(values[16]+values[17])%251
        end
        local state=string.char(unpack(values))
        if previous~=state then
            previous=state
            if lastRows~=#values then
                for i=1,36 do tiles[i]:SetShown(i<=#values*2) end
                lastRows=#values
            end
            drawRows(values,0)
        end
        badge:Show()
    end
    local watcher=CreateFrame("Frame",nil,UIParent)
    local elapsed=1
    watcher:SetScript("OnUpdate",function(_,dt)
        elapsed=elapsed+(dt or 0)
        if current or TF.activeChatBox() or elapsed>=.12 then
            elapsed=0
            update()
        end
    end)
end
